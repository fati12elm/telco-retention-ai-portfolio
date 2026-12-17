"""Orchestration locale du traitement Telco avec des environnements séparés."""
import argparse
from datetime import date
from pathlib import Path
import os
import subprocess

from prefect import flow, get_run_logger, task

ROOT = Path(__file__).resolve().parents[1]
PYTHON = Path(os.getenv('TELCO_WORKFLOW_PYTHON', str(ROOT / '.venv/bin/python')))


@task
def validate_file(source):
    if not source.is_file() or not 0 < source.stat().st_size <= 8 * 1024 * 1024:
        raise ValueError('CSV absent, vide ou supérieur à 8 Mio.')


@task
def score_and_target(source, month, output, demo):
    command = [
        str(PYTHON), '-m', 'scripts.monthly', '--input', str(source), '--month', month,
        '--output', str(output),
    ]
    if demo:
        command.append('--demo')
    result = subprocess.run(command, cwd=ROOT, text=True, capture_output=True)
    if result.returncode:
        raise RuntimeError(result.stderr.strip())
    get_run_logger().info(result.stdout.strip())


@task(retries=2, retry_delay_seconds=2)
def verify_reports(output):
    import json

    expected = ('scores.csv', 'targeting.csv', 'campaign_summary.json', 'monitor.json')
    if not all((output / name).is_file() for name in expected):
        raise RuntimeError('Rapports de campagne incomplets.')
    monitoring = json.loads((output / 'monitor.json').read_text())
    if monitoring['alert']:
        get_run_logger().warning('Dérive détectée. Une revue humaine est requise.')
    return {'output': str(output), 'alert': monitoring['alert'], 'model_version': monitoring['model_version']}


@flow(name='Telco — campagne mensuelle', persist_result=False)
def monthly_flow(source: str, month: str, output: str, demo: bool = False):
    source_path = ROOT / source
    destination = ROOT / output
    validate_file(source_path)
    score_and_target(source_path, month, destination, demo)
    return verify_reports(destination)


@flow(name='Telco — dépôt mensuel', persist_result=False)
def scheduled_monthly():
    month = date.today().strftime('%Y-%m')
    source = f'data/incoming/{month}.csv'
    output = f'reports/monthly/{month}'
    if (ROOT / output).is_dir():
        return verify_reports(ROOT / output)
    if not (ROOT / source).is_file():
        get_run_logger().info('Aucun lot opérationnel déposé pour ce mois.')
        return None
    return monthly_flow(source, month, output)


@flow(name='Telco — surveillance des lots publiés', persist_result=False)
def scheduled_monitoring():
    month = date.today().strftime('%Y-%m')
    output = ROOT / 'reports/monthly' / month
    if not output.exists():
        get_run_logger().info('Aucun lot opérationnel traité ce mois-ci.')
        return None
    return verify_reports(output)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--input')
    parser.add_argument('--month')
    parser.add_argument('--output')
    parser.add_argument('--demo', action='store_true')
    parser.add_argument('--serve', action='store_true')
    args = parser.parse_args()
    if args.serve:
        from prefect import serve
        from prefect.schedules import Cron

        deployments = [
            scheduled_monthly.to_deployment(name='campagne-jour-1',
                                            schedules=[Cron('0 8 1 * *', timezone='Africa/Casablanca')]),
            scheduled_monitoring.to_deployment(name='surveillance-quotidienne',
                                               schedules=[Cron('0 9 * * *', timezone='Africa/Casablanca')]),
        ]
        if os.getenv('TELCO_WORKFLOW_NODE_RED_DEMO') == '1':
            from scripts.prefect_node_red import node_red_demo

            deployments.append(node_red_demo.to_deployment(name='demo-ibm'))
        serve(*deployments, pause_on_shutdown=os.getenv('TELCO_WORKFLOW_CONTINUE_SCHEDULE') != '1')
    else:
        if not all((args.input, args.month, args.output)):
            parser.error('--input, --month et --output sont requis')
        print(monthly_flow(args.input, args.month, args.output, args.demo))


if __name__ == '__main__':
    main()
