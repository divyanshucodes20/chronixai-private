import csv
import os

from jinja2 import Environment, FileSystemLoader, select_autoescape

from chronix.config import CSV_DIR, FROM_EMAIL
from chronix.services.email.resend import send_email
from chronix.utils.mmisc import aggregate_user_stats_from_repos

TEMPLATES_DIR = os.path.join(os.path.dirname(__file__), '../templates')
env = Environment(loader=FileSystemLoader(TEMPLATES_DIR),
                  autoescape=select_autoescape(['html', 'jinja']))

os.makedirs(CSV_DIR, exist_ok=True)


def render_template(template_name, **kwargs):
    template = env.get_template(template_name)
    return template.render(**kwargs)


def send_signup_email(user_email, user_name):
    html = render_template('signup.html', user_name=user_name)
    subject = f"Welcome to ChronixAI, {user_name}!"
    return send_email(to_email=user_email, subject=subject, html=html)


def send_invite_email(invitee_email, invitee_name, inviter_email,
                      inviter_name):
    html = render_template('invite.html',
                           invitee_email=invitee_email,
                           invitee_name=invitee_name,
                           inviter_email=inviter_email,
                           inviter_name=inviter_name)
    subject = f"You've been invited to ChronixAI by {inviter_name}"
    return send_email(to_email=invitee_email, subject=subject, html=html)


def write_user_summary_csv(user_stats, csv_path, aggregated_stats):

    with open(csv_path, 'w', newline='', encoding='utf-8') as f:
        writer = csv.writer(f)
        writer.writerow(["date", "summary"])
        for stat in user_stats:
            writer.writerow([stat.date, stat.summary_text])
        writer.writerow([
            "total_commits", "total_lines_added", "total_lines_deleted",
            "total_files_changed", "total_files_added", "total_files_deleted"
        ])
        writer.writerow([
            aggregated_stats.get("commits", 0),
            aggregated_stats.get("lines_added", 0),
            aggregated_stats.get("lines_deleted", 0),
            aggregated_stats.get("files_changed", 0),
            aggregated_stats.get("files_added", 0),
            aggregated_stats.get("files_deleted", 0)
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


def send_weekly_summary_email(user_email, user_name, csv_dir, user_stats,
                              repo_stats):
    html = render_template('weekly_summary.html', user_name=user_name)
    subject = f"Your Weekly ChronixAI Summary"

    user_csv_path = os.path.join(csv_dir,
                                 f"weekly_user_summary_{user_email}.csv")
    repo_csv_path = os.path.join(csv_dir,
                                 f"weekly_repo_summary_{user_email}.csv")
    aggregated_stats = aggregate_user_stats_from_repos(repo_stats)
    write_user_summary_csv(user_stats, user_csv_path, aggregated_stats)
    write_repo_summary_csv(repo_stats, repo_csv_path)
    return send_email(to_email=user_email,
                      subject=subject,
                      html=html,
                      from_email=FROM_EMAIL,
                      attachments=[user_csv_path, repo_csv_path])


def send_monthly_summary_email(user_email, user_name, csv_dir, user_stats,
                               repo_stats):
    html = render_template('monthly_summary.html', user_name=user_name)
    subject = f"Your Monthly ChronixAI Summary"

    user_csv_path = os.path.join(csv_dir,
                                 f"monthly_user_summary_{user_name}.csv")
    repo_csv_path = os.path.join(csv_dir,
                                 f"monthly_repo_summary_{user_name}.csv")
    aggregated_stats = aggregate_user_stats_from_repos(repo_stats)
    write_user_summary_csv(user_stats, user_csv_path, aggregated_stats)
    write_repo_summary_csv(repo_stats, repo_csv_path)
    return send_email(to_email=user_email,
                      subject=subject,
                      html=html,
                      from_email=FROM_EMAIL,
                      attachments=[user_csv_path, repo_csv_path])
