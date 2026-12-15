# Standard browser form example — replace with source-confirmed bindings
This is an example for a disposable Records module, not a binding for Invest Kadapa.
Native forms or Material/role combobox controls use exact field names/labels. Icon buttons require accessible Edit/Delete labels. Unknown RPC endpoints, nested payloads, custom widgets or foreign-key fixtures need a module adapter. The browser uses your existing testing login.

```json
{
  "auditpilot_document": 1,
  "pages": ["/records"],
  "endpoints": [{"method":"GET","path":"/api/records"}],
  "crud": [],
  "ui_crud": [{
    "name": "Records browser CRUD",
    "page": "/records",
    "collection": "/api/records",
    "id_field": "id",
    "record_field": "",
    "update_method": "PATCH",
    "open_button": "Add",
    "save_button": "Save",
    "edit_button": "Edit",
    "delete_button": "Delete",
    "fields": {"name":"name","description":"description"},
    "create": {"name":"{{run_token}}","description":"Synthetic test record"},
    "update": {"name":"{{run_token}} updated","description":"Changed synthetic test record"}
  }]
}
```

The collection must be listed in a current target declaration with document-crud permission. The runner verifies only records created by this run. Expected d_in values: 0 after create/update, 1 after delete. GET must expose that flag or add source-confirmed db_table/db_id_column and configure local SELECT-only DB verification. A retained soft-deleted record remains in the DB with d_in=1. No SQL writes or cleanup retries are performed in the soft-delete workflow. No assertion says that unbound document prose or every business feature passed.
