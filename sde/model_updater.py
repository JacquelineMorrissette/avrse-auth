from __future__ import print_function
import sys
import gc
from django.db import transaction
from sde import maps

class ModelUpdater:
    def __init__(self, cursor):
        self.cursor = cursor

    @transaction.atomic
    def update_model(self, Model, table_name, no_key=False, batch_size=None):
        offset = 0
        table_map = getattr(maps, Model.__name__)
        inserted = 0

        if no_key:
            print(f"Clearing {Model.__name__}...")
            Model.objects.all().delete()

        while True:
            print(f"Updating {Model.__name__}...   Processing batch starting at offset {offset}...", flush=True)

            query = self.query_from_map(table_name, table_map, limit=batch_size, offset=offset)
            self.cursor.execute(query)
            results = self.cursor.fetchall()

            if not results:
                break  # No more data

            bulk = []

            for result in results:
                if no_key:
                    obj = Model()
                    create = True
                else:
                    try:
                        obj = Model.objects.get(pk=result[0])
                        create = False
                    except Model.DoesNotExist:
                        obj = Model()
                        create = True

                for i, attr in enumerate(map(lambda x: x[0], table_map)):
                    setattr(obj, attr, result[i])

                if create:
                    bulk.append(obj)
                else:
                    obj.save()

            if bulk:
                with transaction.atomic():
                    Model.objects.bulk_create(bulk)
                    inserted += len(bulk)
                    print(f"Inserted {inserted} objects so far...", flush=True)

            offset += batch_size or len(results)
            gc.collect()

        print(f"\nDone: {inserted} objects for {Model.__name__}.")

    def query_from_map(self, table_name, table_map, limit=None, offset=None):
        cols = ", ".join(f"`{col[1]}`" for col in table_map)
        sql = f"SELECT {cols} FROM {table_name}"
        if limit is not None:
            sql += f" LIMIT {limit}"
        if offset is not None:
            sql += f" OFFSET {offset}"
        return sql
