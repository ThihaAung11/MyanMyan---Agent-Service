from src.shared.config import get_settings


class ErrorMonitor:
    def initialize(self) -> None:
        settings = get_settings()
        if not settings.sentry_dsn:
            return

        import sentry_sdk

        sentry_sdk.init(
            dsn=settings.sentry_dsn,
            environment=settings.environment,
            traces_sample_rate=settings.sentry_traces_sample_rate,
        )

    def capture_exception(self, error: BaseException) -> None:
        settings = get_settings()
        if not settings.sentry_dsn:
            return

        import sentry_sdk

        sentry_sdk.capture_exception(error)


error_monitor = ErrorMonitor()
