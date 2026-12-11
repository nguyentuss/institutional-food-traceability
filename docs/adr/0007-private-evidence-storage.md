# ADR 0007: Private file storage, served through views with the tenant rule

Status: Accepted

## Context

Evidence files are photos and lab documents that can hold private data.
With a public media URL, anyone who knows the address can read a file of any organization.

## Decision

Files are saved in a private storage at `KT_PRIVATE_MEDIA_ROOT`, outside the static files.
The path is `<org id>/<model name>/<random name><extension>`.
A view reads the file only for a user of the same organization with the permission `evidence.view`.
The upload accepts `.jpg`, `.jpeg`, `.png`, and `.pdf`, reads the first bytes, and refuses a file over `KT_MAX_UPLOAD_BYTES`.

## Consequences

- The production stack keeps the files in a volume that the `web` container mounts.
- A backup must include the volume and the database together.
- Storage in an object store is possible later by changing the storage class, because the code reaches files only through `private_storage()`.
