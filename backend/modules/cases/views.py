from typing import Any
from uuid import UUID

from django.conf import settings
from django.http import HttpResponse
from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import extend_schema
from rest_framework.parsers import MultiPartParser
from rest_framework.request import Request
from rest_framework.response import Response

from modules.access.api import HasRole, Role, StaffView, actor_of, staff_names
from modules.cases import selectors, services
from modules.cases.models import Paper, Referral
from modules.cases.serializers import (
    AddPaperSerializer,
    AnswerSerializer,
    CasePlanSerializer,
    ChangeNoteSerializer,
    ChangePlanSerializer,
    EmergencyOpenedSerializer,
    EmergencySerializer,
    JoinSerializer,
    MakeReferralSerializer,
    MyCasesSerializer,
    NoteVersionsSerializer,
    NoticesSerializer,
    PapersSerializer,
    Plain,
    ReferralSerializer,
    ReferralsSerializer,
    RemindersSerializer,
    SavedSerializer,
    StartCaseSerializer,
    StepShownSerializer,
    TickSerializer,
    ToStartSerializer,
    WriteNoteSerializer,
)
from modules.core.errors import ApiError
from modules.core.idempotency import KEY_HEADER, once


def read(serializer: type[Plain], data: Any) -> dict[str, Any]:
    form = serializer(data=data)
    form.is_valid(raise_exception=True)
    valid: dict[str, Any] = form.validated_data
    return valid


def saved(row: Any) -> dict[str, Any]:
    """Only the id. The answer is kept for repeats, so it must hold nothing private."""
    return {"id": str(row.pk)}


class CaseView(StaffView):
    policy = HasRole(Role.CASE_WORKER)


class CasesView(CaseView):
    @extend_schema(
        operation_id="myCases",
        summary="The cases of my teams, and guests here who have no plan yet",
        responses={200: MyCasesSerializer},
        tags=["cases"],
    )
    def get(self, request: Request) -> Response:
        return Response(MyCasesSerializer(selectors.my_cases(actor_of(request))).data)

    @extend_schema(
        operation_id="startCase",
        summary="Start a plan for a guest who stays here, and join its team",
        parameters=[KEY_HEADER],
        request=StartCaseSerializer,
        responses={201: SavedSerializer},
        tags=["cases"],
    )
    def post(self, request: Request) -> Response:
        body = read(StartCaseSerializer, request.data)
        actor = actor_of(request)
        return once(
            request,
            lambda: saved(services.start(actor, body["guest"], body["goals"], body["team"])),
        )


class ToStartView(CaseView):
    @extend_schema(
        operation_id="caseToStart",
        summary="A guest without a plan, and who can join the team",
        responses={200: ToStartSerializer},
        tags=["cases"],
    )
    def get(self, request: Request, guest_id: UUID) -> Response:
        _, guest = selectors.to_start(actor_of(request), guest_id)
        return Response(ToStartSerializer(guest).data)


class PlanView(CaseView):
    @extend_schema(
        operation_id="casePlan",
        summary="The plan, the notes and who opened the record",
        responses={200: CasePlanSerializer},
        tags=["cases"],
    )
    def get(self, request: Request, case_ref: str) -> Response:
        actor = actor_of(request)
        case, access = selectors.readable_case(actor, case_ref)
        if access is None:
            services.note_view(actor, case)
        return Response(CasePlanSerializer(selectors.plan(actor, case, access)).data)

    @extend_schema(
        operation_id="changePlan",
        summary="Save the goals and the open steps. Steps that are done stay",
        parameters=[KEY_HEADER],
        request=ChangePlanSerializer,
        responses={200: SavedSerializer},
        tags=["cases"],
    )
    def put(self, request: Request, case_ref: str) -> Response:
        actor = actor_of(request)
        case = selectors.team_case(actor, case_ref)
        body = read(ChangePlanSerializer, request.data)

        def work() -> dict[str, Any]:
            services.change_plan(actor, case, body)
            return saved(case)

        return once(request, work, status=200)


class TeamView(CaseView):
    @extend_schema(
        operation_id="joinCase",
        summary="Add a case worker of this shelter to the team",
        request=JoinSerializer,
        responses={204: None},
        tags=["cases"],
    )
    def post(self, request: Request, case_ref: str) -> Response:
        actor = actor_of(request)
        case = selectors.team_case(actor, case_ref)
        services.join(actor, case, read(JoinSerializer, request.data)["staff"])
        return Response(status=204)


class TeamMemberView(CaseView):
    @extend_schema(
        operation_id="leaveCase",
        summary="Remove someone from the team. The last one cannot leave",
        responses={204: None},
        tags=["cases"],
    )
    def delete(self, request: Request, case_ref: str, staff_id: UUID) -> Response:
        actor = actor_of(request)
        services.leave(actor, selectors.team_case(actor, case_ref), staff_id)
        return Response(status=204)


class TaskView(CaseView):
    @extend_schema(
        operation_id="tickStep",
        summary="Tick or clear one step. Repeating it does no harm",
        request=TickSerializer,
        responses={200: StepShownSerializer},
        tags=["cases"],
    )
    def patch(self, request: Request, task_id: UUID) -> Response:
        done = read(TickSerializer, request.data)["done"]
        return Response(
            StepShownSerializer(
                selectors.step(services.tick(actor_of(request), task_id, done=done))
            ).data
        )


class NotesView(CaseView):
    @extend_schema(
        operation_id="addNote",
        summary="Add a private note",
        parameters=[KEY_HEADER],
        request=WriteNoteSerializer,
        responses={201: SavedSerializer},
        tags=["cases"],
    )
    def post(self, request: Request, case_ref: str) -> Response:
        actor = actor_of(request)
        case = selectors.team_case(actor, case_ref)
        text = read(WriteNoteSerializer, request.data)["text"]
        return once(request, lambda: saved(services.add_note(actor, case, text)))


class NoteView(CaseView):
    @extend_schema(
        operation_id="note",
        summary="One note with its older versions",
        responses={200: NoteVersionsSerializer},
        tags=["cases"],
    )
    def get(self, request: Request, note_id: UUID) -> Response:
        actor = actor_of(request)
        note, case, [newest, *older] = selectors.note(actor, note_id)
        shown = {
            "case": selectors.heading(case, actor),
            "by": selectors.short(staff_names([note.author_id])[note.author_id]),
            "mine": str(note.author_id) == actor.staff_id,
            "written_at": note.written_at,
            "text": newest.text,
            "version": newest.number,
            "older": older,
        }
        return Response(NoteVersionsSerializer(shown).data)

    @extend_schema(
        operation_id="changeNote",
        summary="Save a new version of my note. The old one is kept",
        parameters=[KEY_HEADER],
        request=ChangeNoteSerializer,
        responses={200: SavedSerializer},
        tags=["cases"],
    )
    def put(self, request: Request, note_id: UUID) -> Response:
        body = read(ChangeNoteSerializer, request.data)
        actor = actor_of(request)

        def work() -> dict[str, Any]:
            services.change_note(actor, note_id, **body)
            return {"id": str(note_id)}

        return once(request, work, status=200)


class ReferralsView(CaseView):
    @extend_schema(
        operation_id="referrals",
        summary="The referrals of a case",
        responses={200: ReferralsSerializer},
        tags=["cases"],
    )
    def get(self, request: Request, case_ref: str) -> Response:
        actor = actor_of(request)
        case = selectors.team_case(actor, case_ref)
        shown = {
            "case": selectors.heading(case, actor),
            "referrals": Referral.objects.filter(case=case).order_by("-made_at", "-pk"),
        }
        return Response(ReferralsSerializer(shown).data)

    @extend_schema(
        operation_id="makeReferral",
        summary="Save what a partner may know. Staff print it, nothing is sent",
        parameters=[KEY_HEADER],
        request=MakeReferralSerializer,
        responses={201: SavedSerializer},
        tags=["cases"],
    )
    def post(self, request: Request, case_ref: str) -> Response:
        actor = actor_of(request)
        case = selectors.team_case(actor, case_ref)
        body = read(MakeReferralSerializer, request.data)
        return once(request, lambda: saved(services.refer(actor, case, body)))


class ReferralView(CaseView):
    @extend_schema(
        operation_id="referral",
        summary="One referral, as it can be printed",
        responses={200: ReferralSerializer},
        tags=["cases"],
    )
    def get(self, request: Request, referral_id: UUID) -> Response:
        actor = actor_of(request)
        row = selectors.referral(actor, referral_id)
        shown = {
            "id": row.pk,
            "to": row.to,
            "made_at": row.made_at,
            "answer": row.answer,
            "case": selectors.heading(row.case, actor),
            "text": row.text,
            "by": row.made_by.name,
            "phone": settings.SHELTER_PHONE,
            "remind_on": row.remind_on,
        }
        return Response(ReferralSerializer(shown).data)

    @extend_schema(
        operation_id="answerReferral",
        summary="Save what the partner answered",
        request=AnswerSerializer,
        responses={200: SavedSerializer},
        tags=["cases"],
    )
    def patch(self, request: Request, referral_id: UUID) -> Response:
        actor = actor_of(request)
        answer = read(AnswerSerializer, request.data)["answer"]
        services.save_answer(actor, selectors.referral(actor, referral_id), answer)
        return Response({"id": referral_id})


class PapersView(CaseView):
    parser_classes = (MultiPartParser,)

    @extend_schema(
        operation_id="papers",
        summary="Which identity papers are saved. Never the pictures",
        responses={200: PapersSerializer},
        tags=["cases"],
    )
    def get(self, request: Request, case_ref: str) -> Response:
        actor = actor_of(request)
        case = selectors.team_case(actor, case_ref)
        rows = list(
            Paper.objects.filter(case=case)
            .defer("content")
            .select_related("added_by")
            .order_by("added_at", "pk")
        )
        papers = [
            {
                "id": row.pk,
                "kind": row.kind,
                "by": selectors.short(row.added_by.name),
                "added_at": row.added_at,
            }
            for row in rows
        ]
        shown = {"case": selectors.heading(case, actor), "papers": papers}
        return Response(PapersSerializer(shown).data)

    @extend_schema(
        operation_id="addPaper",
        summary="Keep a copy of a paper, encrypted with its own key",
        parameters=[KEY_HEADER],
        request={"multipart/form-data": AddPaperSerializer},
        responses={201: SavedSerializer},
        tags=["cases"],
    )
    def post(self, request: Request, case_ref: str) -> Response:
        actor = actor_of(request)
        case = selectors.team_case(actor, case_ref)
        if settings.DEMO_MODE and settings.DEMO_CLOCK == "running":
            raise ApiError("demo", "The public demo takes no files from visitors.", status=403)
        body = read(AddPaperSerializer, request.data)
        return once(
            request,
            lambda: saved(services.add_paper(actor, case, kind=body["kind"], **body["file"])),
        )


class PaperView(CaseView):
    @extend_schema(
        operation_id="openPaper",
        summary="Open one paper. This is recorded",
        responses={(200, "application/octet-stream"): OpenApiTypes.BINARY},
        tags=["cases"],
    )
    def get(self, request: Request, paper_id: UUID) -> HttpResponse:
        actor = actor_of(request)
        paper = selectors.paper(actor, paper_id)
        content = services.open_paper(actor, paper)
        # Browsers refuse to show a PDF inside a sandbox. A picture gets one as well.
        picture = paper.content_type.startswith("image/")
        allowed = "sandbox" if picture else "object-src 'self'"
        policy = f"default-src 'none'; style-src 'unsafe-inline'; img-src 'self'; {allowed}"
        return HttpResponse(
            content,
            content_type=paper.content_type,
            headers={
                "Cache-Control": "no-store",
                "Content-Disposition": "inline",
                "Content-Security-Policy": policy,
                "X-Content-Type-Options": "nosniff",
            },
        )

    @extend_schema(
        operation_id="deletePaper",
        summary="Delete the copy for good",
        responses={204: None},
        tags=["cases"],
    )
    def delete(self, request: Request, paper_id: UUID) -> Response:
        actor = actor_of(request)
        services.delete_paper(actor, selectors.paper(actor, paper_id))
        return Response(status=204)


class RemindersView(CaseView):
    @extend_schema(
        operation_id="reminders",
        summary="Steps with a date and referrals without an answer, from my cases",
        responses={200: RemindersSerializer},
        tags=["cases"],
    )
    def get(self, request: Request) -> Response:
        return Response(RemindersSerializer(selectors.reminders(actor_of(request))).data)


class EmergencyAccessView(CaseView):
    """The case has no address here, because someone outside the team does not know it."""

    @extend_schema(
        operation_id="openWithReason",
        summary="Read a case of another team for one hour. The manager and the team are told",
        parameters=[KEY_HEADER],
        request=EmergencySerializer,
        responses={201: EmergencyOpenedSerializer},
        tags=["cases"],
    )
    def post(self, request: Request) -> Response:
        actor = actor_of(request)
        body = read(EmergencySerializer, request.data)

        def work() -> dict[str, Any]:
            case, found = services.open_with_reason(actor, body["who"], body["reason"])
            return {"case": case and str(case), "found": found}

        return once(request, work)


class CloseAccessView(CaseView):
    @extend_schema(
        operation_id="closeAccess",
        summary="Stop reading a case before the hour is over",
        request=None,
        responses={204: None},
        tags=["cases"],
    )
    def post(self, request: Request, case_ref: str) -> Response:
        services.close_access(actor_of(request), case_ref)
        return Response(status=204)


class NoticesView(StaffView):
    policy = HasRole(Role.CASE_WORKER, Role.SHELTER_MANAGER)

    @extend_schema(
        operation_id="caseNotices",
        summary="Who opened a case with a reason, until I have seen it",
        responses={200: NoticesSerializer},
        tags=["cases"],
    )
    def get(self, request: Request) -> Response:
        return Response(NoticesSerializer({"notices": selectors.notices(actor_of(request))}).data)


class NoticeSeenView(StaffView):
    policy = HasRole(Role.CASE_WORKER, Role.SHELTER_MANAGER)

    @extend_schema(
        operation_id="seeCaseNotice",
        summary="I have seen this notice. Others still see it",
        request=None,
        responses={204: None},
        tags=["cases"],
    )
    def post(self, request: Request, access_id: UUID) -> Response:
        services.see_notice(actor_of(request), access_id)
        return Response(status=204)
