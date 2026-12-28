"""DAG Airflow para orquestração diária da Camada Bronze (SEFAZ-AL -> Parquet)."""

from datetime import datetime, timedelta

import pendulum
from airflow import DAG
from airflow.operators.python import PythonOperator

default_args = {
    "owner": "engenharia_dados",
    "depends_on_past": False,
    "retries": 3,
    "retry_delay": timedelta(minutes=10),
}

with DAG(
    dag_id="cesta_basica_maceio_bronze",
    default_args=default_args,
    description="Ingestão diária da API SEFAZ-AL (Maceió IBGE 2704302) para Camada Bronze.",
    schedule_interval="0 0 * * *",
    start_date=datetime(2026, 8, 25, tzinfo=pendulum.timezone("America/Sao_Paulo")),
    catchup=False,
    tags=["cesta_basica", "maceio", "bronze", "lakehouse"],
) as dag:

    def _run_ingestion(**kwargs):
        from cesta_etl.bronze.ingest_sefaz import run_bronze_ingestion

        raw_date = kwargs.get("logical_date")
        exec_dt = (
            pendulum.instance(raw_date).in_tz("America/Sao_Paulo")
            if raw_date
            else pendulum.now("America/Sao_Paulo")
        )
        dag_run = kwargs.get("dag_run")
        target_dt = exec_dt - timedelta(days=1) if dag_run and dag_run.run_id.startswith("manual") else exec_dt
        run_bronze_ingestion(target_date=target_dt.date(), upload=True)

    PythonOperator(
        task_id="ingestao_sefaz_al_bronze",
        python_callable=_run_ingestion,
        provide_context=True,
    )
