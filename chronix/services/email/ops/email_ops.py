import csv
import os

from jinja2 import Environment, FileSystemLoader, select_autoescape
from sqlalchemy import and_, select

from chronix.config import FROM_EMAIL
from chronix.models.stats import RepoDailyStats, UserDailyStats
from chronix.services.email.resend import send_email

TEMPLATES_DIR = os.path.join(os.path.dirname(__file__), '../templates')
env = Environment(loader=FileSystemLoader(TEMPLATES_DIR),
                  autoescape=select_autoescape(['html', 'jinja']))


def render_template(template_name, **kwargs):
    template = env.get_template(template_name)
    return template.render(**kwargs)


async def send_signup_email(user_email, user_name):
    html = render_template('signup.html', user_name=user_name)
    subject = f"Welcome to ChronixAI, {user_name}!"
    return await send_email(to_email=user_email, subject=subject, html=html)


async def send_invite_email(invitee_email, invitee_name, inviter_email,
                            inviter_name):
    html = render_template('invite.html',
                           invitee_email=invitee_email,
                           invitee_name=invitee_name,
                           inviter_email=inviter_email,
                           inviter_name=inviter_name)
    subject = f"You've been invited to ChronixAI by {inviter_name}"
    return await send_email(to_email=invitee_email, subject=subject, html=html)


async def fetch_user_stats(user_id, start_date, end_date, session):
    stmt = select(UserDailyStats).where(
        and_(UserDailyStats.user_id == user_id, UserDailyStats.date
             >= start_date, UserDailyStats.date <= end_date))
    result = await session.execute(stmt)
    return result.scalars().all()


async def fetch_repo_stats(user_id, start_date, end_date, session):
    stmt = select(RepoDailyStats).where(
        and_(RepoDailyStats.user_id == user_id, RepoDailyStats.date
             >= start_date, RepoDailyStats.date <= end_date))
    result = await session.execute(stmt)
    return result.scalars().all()


def write_user_summary_csv(user_stats, csv_path):
    with open(csv_path, 'w', newline='', encoding='utf-8') as f:
        writer = csv.writer(f)
        writer.writerow([
            "date", "summary", "commits", "lines_added", "lines_deleted",
            "files_changed", "files_added", "files_deleted"
        ])
        for stat in user_stats:
            writer.writerow([
                stat.date, stat.summary_text,
                getattr(stat, 'commits', 0),
                getattr(stat, 'lines_added', 0),
                getattr(stat, 'lines_deleted', 0),
                getattr(stat, 'files_changed', 0),
                getattr(stat, 'files_added', 0),
                getattr(stat, 'files_deleted', 0)
            ])


def write_repo_summary_csv(repo_stats, csv_path):
    with open(csv_path, 'w', newline='', encoding='utf-8') as f:
        writer = csv.writer(f)
        writer.writerow([
            "date", "repo_url", "repo_name", "summary", "commits",
            "lines_added", "lines_deleted", "files_changed", "files_added",
            "files_deleted"
        ])
        for stat in repo_stats:
            writer.writerow([
                stat.date, stat.repo_url, stat.repo_name, stat.summary_text,
                stat.commits, stat.lines_added, stat.lines_deleted,
                stat.files_changed, stat.files_added, stat.files_deleted
            ])


async def send_weekly_summary_email(user_email, user_id, user_name, start_date,
                                    end_date, csv_dir, session):
    html = render_template('weekly_summary.html', user_name=user_name)
    subject = f"Your Weekly ChronixAI Summary"
    user_stats = await fetch_user_stats(user_id, start_date, end_date, session)
    repo_stats = await fetch_repo_stats(user_id, start_date, end_date, session)
    user_csv_path = os.path.join(csv_dir,
                                 f"weekly_user_summary_{user_email}.csv")
    repo_csv_path = os.path.join(csv_dir,
                                 f"weekly_repo_summary_{user_email}.csv")
    write_user_summary_csv(user_stats, user_csv_path)
    write_repo_summary_csv(repo_stats, repo_csv_path)
    return await send_email(to_email=user_email,
                            subject=subject,
                            html=html,
                            from_email=FROM_EMAIL,
                            attachments=[user_csv_path, repo_csv_path])


async def send_monthly_summary_email(user_email, user_id, user_name,
                                     start_date, end_date, csv_dir, session):
    html = render_template('monthly_summary.html', user_name=user_name)
    subject = f"Your Monthly ChronixAI Summary"
    user_stats = await fetch_user_stats(user_id, start_date, end_date, session)
    repo_stats = await fetch_repo_stats(user_id, start_date, end_date, session)
    user_csv_path = os.path.join(csv_dir,
                                 f"monthly_user_summary_{user_name}.csv")
    repo_csv_path = os.path.join(csv_dir,
                                 f"monthly_repo_summary_{user_name}.csv")
    write_user_summary_csv(user_stats, user_csv_path)
    write_repo_summary_csv(repo_stats, repo_csv_path)
    return await send_email(to_email=user_email,
                            subject=subject,
                            html=html,
                            from_email=FROM_EMAIL,
                            attachments=[user_csv_path, repo_csv_path])
