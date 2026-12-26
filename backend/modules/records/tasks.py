from celery import shared_task


@shared_task
def delete_old_records() -> None:
    from modules.records.keeping import clean_up_where_it_is_time

    clean_up_where_it_is_time()
