# ADR 0001: Pages from the server with Django templates and htmx

Status: Accepted

## Context

The users are kitchen staff who work fast on shared and often old devices.
The team is small and has no frontend build chain.
The product needs login, migrations, and an admin from the first day.

## Decision

The server renders each page with Django templates.
Htmx swaps small parts of a page, such as the lot search and a new form row.
The project has no single-page frontend and no JavaScript build step.
The htmx file is vendored in `static/js/`.

## Consequences

- The first page is fast and works with a small script.
- Django gives the authentication, the migrations, and the form handling with little code.
- A rich interaction needs more effort than in a frontend framework. The explorer drawing uses one small script.
- A REST API is out of scope. A later API needs its own decision.
- The alternative was FastAPI with React and PostgreSQL. It needs more assembly and more operation work, so the team rejected it.
