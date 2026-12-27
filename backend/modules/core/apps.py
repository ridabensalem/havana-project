from django.apps import AppConfig
from django.conf import settings


class CoreConfig(AppConfig):
    name = "modules.core"
    default_auto_field = "django.db.models.BigAutoField"

    def ready(self) -> None:
        if not settings.OTEL_EXPORTER_OTLP_ENDPOINT:
            return
        from celery import signals
        from opentelemetry.exporter.otlp.proto.http.trace_exporter import OTLPSpanExporter

        from modules.core import tracing

        address = settings.OTEL_EXPORTER_OTLP_ENDPOINT.rstrip("/") + "/v1/traces"
        tracing.start(OTLPSpanExporter(endpoint=address), share=settings.TRACE_SHARE)
        signals.task_prerun.connect(tracing.job_begins)
        signals.task_postrun.connect(tracing.job_ends)
