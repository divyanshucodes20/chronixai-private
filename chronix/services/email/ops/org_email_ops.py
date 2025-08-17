import os

from jinja2 import Environment, FileSystemLoader, select_autoescape
from sqlalchemy import select

from chronix.config import FROM_EMAIL
from chronix.models.org import OrgRepoDailyStats, OrgUserDailyStats
from chronix.services.email.ops.email_ops import (write_repo_summary_csv,
                                                  write_user_summary_csv)
from chronix.services.email.resend import send_email

TEMPLATES_DIR = os.path.join(os.path.dirname(__file__), '../templates')
env = Environment(loader=FileSystemLoader(TEMPLATES_DIR),
                  autoescape=select_autoescape(['html', 'jinja']))


def render_template(template_name, **kwargs):
    template = env.get_template(template_name)
    return template.render(**kwargs)


async def send_org_signup_email(user_email, user_name, org_name):
    html = render_template('org_signup.html',
                           user_name=user_name,
                           org_name=org_name)
    subject = f"You’re now connected to {org_name} on ChronixAI – org-level insights enabled"
    return send_email(to_email=user_email, subject=subject, html=html)


async def fetch_org_user_stats(org_id: str, start_date, end_date, session,
                               user_id: str):
    stmt = select(OrgUserDailyStats).where(
        OrgUserDailyStats.org_id == org_id, OrgUserDailyStats.date
        >= start_date, OrgUserDailyStats.date <= end_date,
        OrgUserDailyStats.user_id == user_id)
    result = await session.execute(stmt)
    return result.scalars().all()


async def fetch_org_repo_stats(org_id: str, start_date, end_date, session,
                               user_id: str):
    stmt = select(OrgRepoDailyStats).where(
        OrgRepoDailyStats.org_id == org_id, OrgRepoDailyStats.date
        >= start_date, OrgRepoDailyStats.date <= end_date,
        OrgRepoDailyStats.user_id == user_id)
    result = await session.execute(stmt)
    return result.scalars().all()


async def send_weekly_org_summary_email(org_email, org_id, org_name,
                                        start_date, end_date, csv_dir, session,
                                        user_id: str, user_name: str):
    html = render_template('weekly_org_summary.html',
                           org_name=org_name,
                           user_name=user_name)
    subject = f"Your Weekly ({org_name}) Summary"
    user_stats = await fetch_org_user_stats(org_id, start_date, end_date,
                                            session, user_id)
    repo_stats = await fetch_org_repo_stats(org_id, start_date, end_date,
                                            session, user_id)

    user_csv_path = os.path.join(csv_dir,
                                 f"weekly_org_user_summary_{org_name}.csv")
    repo_csv_path = os.path.join(csv_dir,
                                 f"weekly_org_repo_summary_{org_name}.csv")

    write_user_summary_csv(user_stats, user_csv_path)
    write_repo_summary_csv(repo_stats, repo_csv_path)

    return send_email(to_email=org_email,
                      subject=subject,
                      html=html,
                      from_email=FROM_EMAIL,
                      attachments=[user_csv_path, repo_csv_path])


async def send_monthly_org_summary_email(org_email, org_id, org_name,
                                         start_date, end_date, csv_dir,
                                         session, user_id: str,
                                         user_name: str):
    html = render_template('monthly_org_summary.html',
                           org_name=org_name,
                           user_name=user_name)
    subject = f"Your Monthly ({org_name}) Summary"
    user_stats = await fetch_org_user_stats(org_id, start_date, end_date,
                                            session, user_id)
    repo_stats = await fetch_org_repo_stats(org_id, start_date, end_date,
                                            session, user_id)

    user_csv_path = os.path.join(csv_dir,
                                 f"monthly_org_user_summary_{org_name}.csv")
    repo_csv_path = os.path.join(csv_dir,
                                 f"monthly_org_repo_summary_{org_name}.csv")

    write_user_summary_csv(user_stats, user_csv_path)
    write_repo_summary_csv(repo_stats, repo_csv_path)

    return send_email(to_email=org_email,
                      subject=subject,
                      html=html,
                      from_email=FROM_EMAIL,
                      attachments=[user_csv_path, repo_csv_path])
