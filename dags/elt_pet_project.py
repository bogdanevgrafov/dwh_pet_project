from datetime import datetime, timedelta

from airflow.providers.standard.operators.python import PythonOperator
from airflow.sdk import DAG, TaskGroup
from airflow.providers.standard.sensors.filesystem import FileSensor
from airflow.providers.standard.operators.bash import BashOperator
from airflow.providers.standard.operators.empty import EmptyOperator

from load_data import extract_load

dag = DAG(
    dag_id="elt_pet_project",
    start_date=datetime(2026, 1, 1),
    schedule=timedelta(minutes=1),
    catchup=False,
    max_active_runs=1,
)
with dag:
    start = EmptyOperator(
        task_id="start"
    )

    with TaskGroup("catch_file") as catch_file:
        wait_batch = FileSensor(
            task_id='wait_batch',
            filepath='/opt/airflow/data/incoming/ready.flag',
            poke_interval=10,
            timeout=120,
            mode="reschedule",
            soft_fail=True,
        )

        remove_flag = BashOperator(
            task_id='remove_flag',
            bash_command="rm -f /opt/airflow/data/incoming/ready.flag",
        )

        wait_batch >> remove_flag

    with TaskGroup("work_with_data") as work_with_data:
        load_data = PythonOperator(
            task_id='load_data',
            python_callable=extract_load,
        )

        archive_batch = BashOperator(
            task_id='archive_batch',
            bash_command=(
                "mkdir -p /opt/airflow/data/archive && "
                "mv /opt/airflow/data/incoming/{{ ti.xcom_pull(task_ids='work_with_data.load_data') }} "
                "/opt/airflow/data/archive/{{ ti.xcom_pull(task_ids='work_with_data.load_data') }}_{{ ts_nodash }}"
            )
        )

        run_dbt = BashOperator(
            task_id='run_dbt',
            bash_command='docker exec dbt dbt build',
        )

        load_data >> [archive_batch, run_dbt]

    end = EmptyOperator(
        task_id='end',
    )

    start >> catch_file >> work_with_data >> end
