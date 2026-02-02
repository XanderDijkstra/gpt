from pydantic_settings import BaseSettings, SettingsConfigDict


class AgencyProfile:
    """Represents the bidding agency's profile for Kill-Check analysis."""

    def __init__(
        self,
        annual_revenue: float = 0,
        certifications: list[str] | None = None,
        location: str = "",
        employee_count: int = 0,
    ):
        self.annual_revenue = annual_revenue
        self.certifications = certifications or []
        self.location = location
        self.employee_count = employee_count


class Settings(BaseSettings):
    # Doffin API
    doffin_api_base_url: str = "https://dof-notices-prod-api.developer.azure-api.net"
    doffin_public_api_url: str = "https://betaapi.doffin.no/public/v2"
    doffin_subscription_key: str = ""

    # Database
    database_url: str = "sqlite+aiosqlite:///./doffin_scout.db"

    # LLM
    llm_provider: str = "anthropic"  # "anthropic" or "gemini"
    anthropic_api_key: str = ""
    gemini_api_key: str = ""

    # Notifications
    slack_webhook_url: str = ""
    smtp_host: str = ""
    smtp_port: int = 587
    smtp_user: str = ""
    smtp_password: str = ""
    notification_email_to: str = ""

    # Agency profile for Kill-Check
    agency_annual_revenue: float = 5_000_000
    agency_certifications: str = "ISO9001,ISO27001"
    agency_location: str = "Oslo"
    agency_employee_count: int = 25

    # Polling
    poll_interval_hours: int = 6

    # CPV codes to monitor
    monitored_cpv_codes: list[str] = [
        "72000000-5",  # IT services
        "79340000-9",  # Advertising and marketing
        "48000000-8",  # Software packages / Information systems
        "72200000-7",  # Software programming / Consultancy
    ]

    @property
    def agency_profile(self) -> AgencyProfile:
        return AgencyProfile(
            annual_revenue=self.agency_annual_revenue,
            certifications=[
                c.strip()
                for c in self.agency_certifications.split(",")
                if c.strip()
            ],
            location=self.agency_location,
            employee_count=self.agency_employee_count,
        )

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8")


settings = Settings()
