import os

from jinja2 import Environment, FileSystemLoader, select_autoescape

from chronix.config import CSV_DIR, FROM_EMAIL
from chronix.services.email.ops.email_ops import (write_repo_summary_csv,
                                                  write_user_summary_csv)
from chronix.services.email.resend import send_email
from chronix.utils.mmisc import aggregate_user_stats_from_repos

TEMPLATES_DIR = os.path.join(os.path.dirname(__file__), '../templates')
env = Environment(loader=FileSystemLoader(TEMPLATES_DIR),
                  autoescape=select_autoescape(['html', 'jinja']))
os.makedirs(CSV_DIR, exist_ok=True)


def render_template(template_name, **kwargs):
    template = env.get_template(template_name)
    return template.render(**kwargs)


def send_org_signup_email(user_email, user_name, org_name):
    html = render_template('org_signup.html',
                           user_name=user_name,
                           org_name=org_name)
    subject = f"You’re now connected to {org_name} on ChronixAI – org-level insights enabled"
    return send_email(to_email=user_email, subject=subject, html=html)


def send_weekly_org_summary_email(org_email, org_name, csv_dir, user_name,
                                  repo_stats, user_stats):
    html = render_template('weekly_org_summary.html',
                           org_name=org_name,
                           user_name=user_name)
    subject = f"Your Weekly ({org_name}) Summary"

    user_csv_path = os.path.join(csv_dir,
                                 f"weekly_org_user_summary_{org_name}.csv")
    repo_csv_path = os.path.join(csv_dir,
                                 f"weekly_org_repo_summary_{org_name}.csv")
    aggregated_stats = aggregate_user_stats_from_repos(repo_stats)
    write_user_summary_csv(user_stats, user_csv_path, aggregated_stats)
    write_repo_summary_csv(repo_stats, repo_csv_path)

    return send_email(to_email=org_email,
                      subject=subject,
                      html=html,
                      from_email=FROM_EMAIL,
                      attachments=[user_csv_path, repo_csv_path])


def send_monthly_org_summary_email(org_email, org_name, csv_dir, user_name,
                                   repo_stats, user_stats):
    html = render_template('monthly_org_summary.html',
                           org_name=org_name,
                           user_name=user_name)
    subject = f"Your Monthly ({org_name}) Summary"

    user_csv_path = os.path.join(csv_dir,
                                 f"monthly_org_user_summary_{org_name}.csv")
    repo_csv_path = os.path.join(csv_dir,
                                 f"monthly_org_repo_summary_{org_name}.csv")
    aggregated_stats = aggregate_user_stats_from_repos(repo_stats)
    write_user_summary_csv(user_stats, user_csv_path, aggregated_stats)
    write_repo_summary_csv(repo_stats, repo_csv_path)

    return send_email(to_email=org_email,
                      subject=subject,
                      html=html,
                      from_email=FROM_EMAIL,
                      attachments=[user_csv_path, repo_csv_path])
