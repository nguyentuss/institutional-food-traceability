<!-- Written by `manage.py export_diagrams`. Do not edit by hand. -->

### Accounts

```mermaid
erDiagram
    Membership |o--|| User : user
    Membership }o--|| Organization : org
    Membership {
        bigint id PK
        bigint user_id FK, UK
        bigint org_id FK
        string role
    }
    Organization {
        bigint id PK
        string name UK
        datetime created_at "optional"
    }
    User {
        bigint id PK
        string password
        datetime last_login "optional"
        bool is_superuser
        string username UK
        string first_name "optional"
        string last_name "optional"
        string email "optional"
        bool is_staff
        bool is_active
        datetime date_joined
        bool must_change_password
    }
```

### Operations

```mermaid
erDiagram
    BatchLotUse }o--|| PreparationBatch : batch
    BatchLotUse }o--|| Lot : lot
    Delivery }o--|| Supplier : supplier
    Delivery }o--o| User : receiver
    Delivery }o--o| Delivery : duplicate_of
    DeliveryLine }o--|| Delivery : delivery
    DeliveryLine }o--|| Product : product
    DeliveryLine }o--o| Lot : lot
    Lot }o--o| Supplier : supplier
    Lot }o--|| Product : product
    MealBatch }o--|| Meal : meal
    MealBatch }o--|| PreparationBatch : batch
    PreparationBatch }o--o| User : cook
    ProvenanceChange }o--o| User : actor
    RetainedSample }o--|| Meal : meal
    RetainedSample }o--o| PreparationBatch : batch
    RetainedSample }o--o| ServingSession : session
    RetainedSample }o--o| User : keeper
    ServingSession }o--|| ServingLocation : location
    SessionMeal }o--|| ServingSession : session
    SessionMeal }o--|| Meal : meal
    SupplierAlias }o--|| Supplier : supplier
    BatchLotUse {
        bigint id PK
        bigint batch_id FK
        bigint lot_id FK
        decimal qty_used "optional"
        string provenance
        string basis "optional"
    }
    Delivery {
        bigint id PK
        bigint org_id FK
        bigint supplier_id FK
        datetime received_at
        bigint receiver_id FK "optional"
        string invoice_ref "optional"
        string state
        bigint duplicate_of_id FK "optional"
        text duplicate_note "optional"
    }
    DeliveryLine {
        bigint id PK
        bigint delivery_id FK
        bigint product_id FK
        decimal qty_received
        decimal qty_invoiced "optional"
        decimal qty_settled "optional"
        string settle_note "optional"
        string unit
        bigint lot_id FK "optional"
        bool rejected
        string reject_reason "optional"
        file photo "optional"
    }
    Lot {
        bigint id PK
        bigint org_id FK
        bigint supplier_id FK "optional"
        bigint product_id FK
        string external_code "optional"
        string proxy_code "optional"
        string status
        datetime created_at "optional"
    }
    Meal {
        bigint id PK
        bigint org_id FK
        string name
        date date
    }
    MealBatch {
        bigint id PK
        bigint meal_id FK
        bigint batch_id FK
    }
    PreparationBatch {
        bigint id PK
        bigint org_id FK
        string dish
        string kitchen
        datetime started_at
        bigint cook_id FK "optional"
        text notes "optional"
        bool entered_late
    }
    Product {
        bigint id PK
        bigint org_id FK
        string name
        json unit_options "optional"
    }
    ProvenanceChange {
        bigint id PK
        bigint org_id FK
        int content_type_id FK
        bigint object_id
        string from_state "optional"
        string to_state
        json fields
        bigint actor_id FK "optional"
        datetime created_at "optional"
    }
    RetainedSample {
        bigint id PK
        bigint org_id FK
        bigint meal_id FK
        bigint batch_id FK "optional"
        bigint session_id FK "optional"
        datetime taken_at
        bigint keeper_id FK "optional"
        string storage_slot "optional"
        string provenance
    }
    ServingLocation {
        bigint id PK
        bigint org_id FK
        string name
    }
    ServingSession {
        bigint id PK
        bigint org_id FK
        bigint location_id FK
        date date
        string slot
        string roster_ref "optional"
        int headcount
        int roster_count
        bool headcount_mismatch
        text notes "optional"
    }
    SessionMeal {
        bigint id PK
        bigint session_id FK
        bigint meal_id FK
    }
    Supplier {
        bigint id PK
        bigint org_id FK
        string canonical_name
        json external_ids "optional"
    }
    SupplierAlias {
        bigint id PK
        bigint org_id FK
        bigint supplier_id FK
        string alias
    }
```

### Incidents

```mermaid
erDiagram
    HoldAction }o--|| Incident : incident
    HoldAction }o--o| Lot : scope_lot
    HoldAction }o--o| PreparationBatch : scope_batch
    HoldAction }o--o| Meal : scope_meal
    HoldAction }o--o| User : assignee
    HoldAction }o--o| User : confirmed_by
    Incident }o--o| User : reported_by
    Incident }o--o{ Lot : suspect_lots
    Incident }o--o{ ServingSession : common_sessions
    Incident }o--o{ Meal : common_meals
    Notification }o--|| Incident : incident
    Notification }o--o| User : sent_by
    HoldAction {
        bigint id PK
        bigint org_id FK
        bigint incident_id FK
        bigint scope_lot_id FK "optional"
        bigint scope_batch_id FK "optional"
        bigint scope_meal_id FK "optional"
        string scope_note "optional"
        bigint assignee_id FK "optional"
        datetime deadline "optional"
        string state
        file evidence_file "optional"
        text evidence_note "optional"
        bigint confirmed_by_id FK "optional"
        datetime confirmed_at "optional"
        datetime created_at "optional"
    }
    Incident {
        bigint id PK
        bigint org_id FK
        string title
        string state
        bigint reported_by_id FK "optional"
        datetime reported_at
        int case_count
        text common_meals_note "optional"
        text sample_status "optional"
        text cause "optional"
        text corrective_list "optional"
        text false_alarm_reason "optional"
    }
    Notification {
        bigint id PK
        bigint org_id FK
        bigint incident_id FK
        string audience
        string subject
        text body
        text why "optional"
        text what_next "optional"
        string by_when "optional"
        string evidence_ref "optional"
        string state_at_send
        bigint sent_by_id FK "optional"
        datetime sent_at
        bool simulated_external
    }
```

### Evidence

```mermaid
erDiagram
    AuditEntry }o--o| User : actor
    AuditEntry }o--o| Incident : incident
    EvidenceItem }o--o| User : uploader
    EvidenceItem }o--o| Delivery : delivery
    EvidenceItem }o--o| PreparationBatch : batch
    EvidenceItem }o--o| RetainedSample : sample
    EvidenceItem }o--o| Incident : incident
    EvidenceItem }o--o| HoldAction : hold
    EvidenceItem }o--o| EvidenceItem : supersedes
    AuditEntry {
        bigint id PK
        bigint org_id FK
        bigint seq
        bigint actor_id FK "optional"
        string action
        datetime timestamp
        string object_type
        string object_id
        text detail "optional"
        bigint incident_id FK "optional"
        string prev_hash "optional"
        string entry_hash "optional"
    }
    EvidenceItem {
        bigint id PK
        bigint org_id FK
        string source
        bigint uploader_id FK "optional"
        datetime timestamp
        string kind
        bigint delivery_id FK "optional"
        bigint batch_id FK "optional"
        bigint sample_id FK "optional"
        bigint incident_id FK "optional"
        bigint hold_id FK "optional"
        file file "optional"
        string file_name "optional"
        string file_sha256 "optional"
        text note "optional"
        string provenance
        bigint supersedes_id FK "optional"
    }
```

### All tables

```mermaid
erDiagram
    Membership |o--|| User : user
    Membership }o--|| Organization : org
    AuditEntry }o--|| Organization : org
    AuditEntry }o--o| User : actor
    AuditEntry }o--o| Incident : incident
    EvidenceItem }o--|| Organization : org
    EvidenceItem }o--o| User : uploader
    EvidenceItem }o--o| Delivery : delivery
    EvidenceItem }o--o| PreparationBatch : batch
    EvidenceItem }o--o| RetainedSample : sample
    EvidenceItem }o--o| Incident : incident
    EvidenceItem }o--o| HoldAction : hold
    EvidenceItem }o--o| EvidenceItem : supersedes
    HoldAction }o--|| Organization : org
    HoldAction }o--|| Incident : incident
    HoldAction }o--o| Lot : scope_lot
    HoldAction }o--o| PreparationBatch : scope_batch
    HoldAction }o--o| Meal : scope_meal
    HoldAction }o--o| User : assignee
    HoldAction }o--o| User : confirmed_by
    Incident }o--|| Organization : org
    Incident }o--o| User : reported_by
    Incident }o--o{ Lot : suspect_lots
    Incident }o--o{ ServingSession : common_sessions
    Incident }o--o{ Meal : common_meals
    Notification }o--|| Organization : org
    Notification }o--|| Incident : incident
    Notification }o--o| User : sent_by
    BatchLotUse }o--|| PreparationBatch : batch
    BatchLotUse }o--|| Lot : lot
    Delivery }o--|| Organization : org
    Delivery }o--|| Supplier : supplier
    Delivery }o--o| User : receiver
    Delivery }o--o| Delivery : duplicate_of
    DeliveryLine }o--|| Delivery : delivery
    DeliveryLine }o--|| Product : product
    DeliveryLine }o--o| Lot : lot
    Lot }o--|| Organization : org
    Lot }o--o| Supplier : supplier
    Lot }o--|| Product : product
    Meal }o--|| Organization : org
    MealBatch }o--|| Meal : meal
    MealBatch }o--|| PreparationBatch : batch
    PreparationBatch }o--|| Organization : org
    PreparationBatch }o--o| User : cook
    Product }o--|| Organization : org
    ProvenanceChange }o--|| Organization : org
    ProvenanceChange }o--o| User : actor
    RetainedSample }o--|| Organization : org
    RetainedSample }o--|| Meal : meal
    RetainedSample }o--o| PreparationBatch : batch
    RetainedSample }o--o| ServingSession : session
    RetainedSample }o--o| User : keeper
    ServingLocation }o--|| Organization : org
    ServingSession }o--|| Organization : org
    ServingSession }o--|| ServingLocation : location
    SessionMeal }o--|| ServingSession : session
    SessionMeal }o--|| Meal : meal
    Supplier }o--|| Organization : org
    SupplierAlias }o--|| Organization : org
    SupplierAlias }o--|| Supplier : supplier
    Membership {
        bigint id PK
        bigint user_id FK, UK
        bigint org_id FK
        string role
    }
    Organization {
        bigint id PK
        string name UK
        datetime created_at "optional"
    }
    User {
        bigint id PK
        string password
        datetime last_login "optional"
        bool is_superuser
        string username UK
        string first_name "optional"
        string last_name "optional"
        string email "optional"
        bool is_staff
        bool is_active
        datetime date_joined
        bool must_change_password
    }
    AuditEntry {
        bigint id PK
        bigint org_id FK
        bigint seq
        bigint actor_id FK "optional"
        string action
        datetime timestamp
        string object_type
        string object_id
        text detail "optional"
        bigint incident_id FK "optional"
        string prev_hash "optional"
        string entry_hash "optional"
    }
    EvidenceItem {
        bigint id PK
        bigint org_id FK
        string source
        bigint uploader_id FK "optional"
        datetime timestamp
        string kind
        bigint delivery_id FK "optional"
        bigint batch_id FK "optional"
        bigint sample_id FK "optional"
        bigint incident_id FK "optional"
        bigint hold_id FK "optional"
        file file "optional"
        string file_name "optional"
        string file_sha256 "optional"
        text note "optional"
        string provenance
        bigint supersedes_id FK "optional"
    }
    HoldAction {
        bigint id PK
        bigint org_id FK
        bigint incident_id FK
        bigint scope_lot_id FK "optional"
        bigint scope_batch_id FK "optional"
        bigint scope_meal_id FK "optional"
        string scope_note "optional"
        bigint assignee_id FK "optional"
        datetime deadline "optional"
        string state
        file evidence_file "optional"
        text evidence_note "optional"
        bigint confirmed_by_id FK "optional"
        datetime confirmed_at "optional"
        datetime created_at "optional"
    }
    Incident {
        bigint id PK
        bigint org_id FK
        string title
        string state
        bigint reported_by_id FK "optional"
        datetime reported_at
        int case_count
        text common_meals_note "optional"
        text sample_status "optional"
        text cause "optional"
        text corrective_list "optional"
        text false_alarm_reason "optional"
    }
    Notification {
        bigint id PK
        bigint org_id FK
        bigint incident_id FK
        string audience
        string subject
        text body
        text why "optional"
        text what_next "optional"
        string by_when "optional"
        string evidence_ref "optional"
        string state_at_send
        bigint sent_by_id FK "optional"
        datetime sent_at
        bool simulated_external
    }
    BatchLotUse {
        bigint id PK
        bigint batch_id FK
        bigint lot_id FK
        decimal qty_used "optional"
        string provenance
        string basis "optional"
    }
    Delivery {
        bigint id PK
        bigint org_id FK
        bigint supplier_id FK
        datetime received_at
        bigint receiver_id FK "optional"
        string invoice_ref "optional"
        string state
        bigint duplicate_of_id FK "optional"
        text duplicate_note "optional"
    }
    DeliveryLine {
        bigint id PK
        bigint delivery_id FK
        bigint product_id FK
        decimal qty_received
        decimal qty_invoiced "optional"
        decimal qty_settled "optional"
        string settle_note "optional"
        string unit
        bigint lot_id FK "optional"
        bool rejected
        string reject_reason "optional"
        file photo "optional"
    }
    Lot {
        bigint id PK
        bigint org_id FK
        bigint supplier_id FK "optional"
        bigint product_id FK
        string external_code "optional"
        string proxy_code "optional"
        string status
        datetime created_at "optional"
    }
    Meal {
        bigint id PK
        bigint org_id FK
        string name
        date date
    }
    MealBatch {
        bigint id PK
        bigint meal_id FK
        bigint batch_id FK
    }
    PreparationBatch {
        bigint id PK
        bigint org_id FK
        string dish
        string kitchen
        datetime started_at
        bigint cook_id FK "optional"
        text notes "optional"
        bool entered_late
    }
    Product {
        bigint id PK
        bigint org_id FK
        string name
        json unit_options "optional"
    }
    ProvenanceChange {
        bigint id PK
        bigint org_id FK
        int content_type_id FK
        bigint object_id
        string from_state "optional"
        string to_state
        json fields
        bigint actor_id FK "optional"
        datetime created_at "optional"
    }
    RetainedSample {
        bigint id PK
        bigint org_id FK
        bigint meal_id FK
        bigint batch_id FK "optional"
        bigint session_id FK "optional"
        datetime taken_at
        bigint keeper_id FK "optional"
        string storage_slot "optional"
        string provenance
    }
    ServingLocation {
        bigint id PK
        bigint org_id FK
        string name
    }
    ServingSession {
        bigint id PK
        bigint org_id FK
        bigint location_id FK
        date date
        string slot
        string roster_ref "optional"
        int headcount
        int roster_count
        bool headcount_mismatch
        text notes "optional"
    }
    SessionMeal {
        bigint id PK
        bigint session_id FK
        bigint meal_id FK
    }
    Supplier {
        bigint id PK
        bigint org_id FK
        string canonical_name
        json external_ids "optional"
    }
    SupplierAlias {
        bigint id PK
        bigint org_id FK
        bigint supplier_id FK
        string alias
    }
```
