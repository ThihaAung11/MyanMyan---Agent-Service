from dataclasses import dataclass
from html import escape


@dataclass(frozen=True)
class EmailContent:
    subject: str
    html: str
    text: str


def build_otp_email(
    *,
    otp_code: str,
    purpose: str,
    expires_minutes: int,
) -> EmailContent:
    safe_code = escape(otp_code)
    safe_purpose = escape(purpose)
    subject = f"Your Myan Myan {safe_purpose} code"
    text = (
        f"Your Myan Myan {purpose} code is {otp_code}. "
        f"It expires in {expires_minutes} minutes."
    )
    html = f"""
<!doctype html>
<html lang="en">
  <body style="margin:0;background:#f6f7f9;font-family:Arial,sans-serif;color:#1f2937;">
    <table role="presentation" width="100%" cellspacing="0" cellpadding="0" style="padding:32px 16px;">
      <tr>
        <td align="center">
          <table role="presentation" width="100%" cellspacing="0" cellpadding="0" style="max-width:520px;background:#ffffff;border:1px solid #e5e7eb;border-radius:12px;overflow:hidden;">
            <tr>
              <td style="padding:28px 32px 8px;">
                <div style="font-size:14px;font-weight:700;color:#0f766e;letter-spacing:.04em;text-transform:uppercase;">Myan Myan</div>
                <h1 style="margin:16px 0 8px;font-size:24px;line-height:1.3;color:#111827;">Verification code</h1>
                <p style="margin:0;color:#4b5563;font-size:15px;line-height:1.6;">
                  Use this code to continue your {safe_purpose} flow.
                </p>
              </td>
            </tr>
            <tr>
              <td style="padding:20px 32px;">
                <div style="background:#f0fdfa;border:1px solid #99f6e4;border-radius:10px;padding:22px;text-align:center;">
                  <div style="font-size:34px;line-height:1;font-weight:800;letter-spacing:8px;color:#115e59;">{safe_code}</div>
                </div>
              </td>
            </tr>
            <tr>
              <td style="padding:0 32px 28px;">
                <p style="margin:0;color:#4b5563;font-size:14px;line-height:1.6;">
                  This code expires in {expires_minutes} minutes. If you did not request it, you can ignore this email.
                </p>
              </td>
            </tr>
          </table>
        </td>
      </tr>
    </table>
  </body>
</html>
""".strip()
    return EmailContent(subject=subject, html=html, text=text)
