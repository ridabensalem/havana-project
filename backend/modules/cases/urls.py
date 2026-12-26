from django.urls import path

from modules.cases import views

urlpatterns = [
    path("cases", views.CasesView.as_view()),
    path("cases/start/<uuid:guest_id>", views.ToStartView.as_view()),
    path("cases/<str:case_ref>", views.PlanView.as_view()),
    path("cases/<str:case_ref>/team", views.TeamView.as_view()),
    path("cases/<str:case_ref>/team/<uuid:staff_id>", views.TeamMemberView.as_view()),
    path("cases/<str:case_ref>/notes", views.NotesView.as_view()),
    path("cases/<str:case_ref>/referrals", views.ReferralsView.as_view()),
    path("cases/<str:case_ref>/papers", views.PapersView.as_view()),
    path("cases/<str:case_ref>/close-access", views.CloseAccessView.as_view()),
    path("tasks/<uuid:task_id>", views.TaskView.as_view()),
    path("notes/<uuid:note_id>", views.NoteView.as_view()),
    path("referrals/<uuid:referral_id>", views.ReferralView.as_view()),
    path("papers/<uuid:paper_id>", views.PaperView.as_view()),
    path("reminders", views.RemindersView.as_view()),
    path("emergency-access", views.EmergencyAccessView.as_view()),
    path("case-notices", views.NoticesView.as_view()),
    path("case-notices/<uuid:access_id>/seen", views.NoticeSeenView.as_view()),
]
