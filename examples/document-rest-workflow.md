# Disposable Records workflow

This example requires a REST collection that accepts POST, GET /{id}, PATCH /{id} and DELETE /{id}. Replace collection/field names with the application's documented contract. The example is not a promise that a project has these endpoints. The target declaration must allow this exact disposable collection.

1. Create one record containing the unique audit marker and a description with a single quote.
2. Read that exact newly created record and compare its submitted fields.
3. Update its fields and read back to verify persistence.
4. Soft-delete only this owned test record; verify that the row remains with d_in=1. Active create/update records must have d_in=0. An API 404 alone is not proof of a retained soft-deleted row.

```json
{
  "auditpilot_document": 1,
  "pages": ["/dashboard"],
  "endpoints": [{"method": "GET", "path": "/api/health"}],
  "crud": [{
    "name": "Disposable records lifecycle",
    "collection": "/api/test-records",
    "id_field": "id",
    "record_field": "",
    "update_method": "PATCH",
    "delete_mode": "soft",
    "create": {"name": "{{run_token}}", "description": "Developer's test"},
    "update": {"name": "{{run_token}}-updated", "description": "Updated test description"}
  }]
}
```

`id_field` is the dot path in the create response (e.g. `data.id`). `record_field` is the optional dot path to the record object in each read response (e.g. `data`). The fixture adapter compares flat primitive fields exactly. Server-normalized/generated values need a dedicated contract adapter rather than guessed equality. Both create and update fixtures must retain `{{run_token}}`. No real credentials, payment data or production identifiers belong here.
