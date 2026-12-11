<!-- Written by `manage.py export_diagrams`. Do not edit by hand. -->

| Permission | `KITCHEN_STAFF` | `STOREKEEPER` | `SITE_MANAGER` | `FOOD_SERVICE_MANAGER` | `INCIDENT_MANAGER` | `AUTHORITY_READONLY` | `ORG_ADMIN` |
| --- | --- | --- | --- | --- | --- | --- | --- |
| `receiving.view` | yes | yes | yes | yes | yes | no | yes |
| `receiving.create` | yes | yes | yes | yes | no | no | yes |
| `batch.view` | yes | yes | yes | yes | yes | no | yes |
| `batch.create` | yes | yes | no | yes | no | no | yes |
| `session.view` | yes | yes | yes | yes | yes | no | yes |
| `session.create` | yes | yes | yes | yes | no | no | yes |
| `sample.view` | yes | yes | yes | yes | yes | no | yes |
| `sample.create` | yes | yes | no | yes | no | no | yes |
| `trace.view` | yes | yes | yes | yes | yes | yes | yes |
| `exceptions.view` | no | yes | yes | yes | yes | no | yes |
| `exceptions.resolve` | no | yes | yes | yes | yes | no | yes |
| `incident.view` | yes | yes | yes | yes | yes | yes | yes |
| `incident.create` | yes | yes | yes | yes | yes | no | yes |
| `incident.transition` | no | no | no | yes | yes | no | yes |
| `hold.manage` | no | no | no | yes | yes | no | yes |
| `hold.confirm` | yes | yes | yes | yes | yes | no | yes |
| `notify.send` | no | no | no | yes | yes | no | yes |
| `evidence.view` | yes | yes | yes | yes | yes | yes | yes |
| `evidence.create` | yes | yes | yes | yes | yes | no | yes |
| `report.view` | no | no | yes | yes | yes | yes | yes |
| `audit.view` | no | no | yes | yes | yes | yes | yes |
| `user.manage` | no | no | no | no | no | no | yes |
