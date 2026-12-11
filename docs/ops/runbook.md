# Runbook

Each section has one task, with the trigger, the numbered steps, and the result that shows success.
The commands use the alias `dc` for `docker compose -f docker-compose.prod.yml`.
For the first start, read [Deploy](deploy.md).

## Deploy a new version

Trigger: a release exists and its image is in the registry.

1. Set `KT_IMAGE` in `.env` to the new version tag.
2. Run `dc pull`.
3. Run `dc run --rm migrate`.
4. Run `dc up -d web scheduler`.
5. Run `curl -H 'X-Forwarded-Proto: https' http://localhost:8000/healthz`.

Success: the health URL returns `200`, and the login page loads.

## Roll back

Trigger: the new version fails after a deploy.

1. Set `KT_IMAGE` in `.env` to the tag before.
2. Run `dc pull`.
3. Run `dc up -d web scheduler`.
4. If the new version ran a migration that cannot be reversed, stop `web` and restore the backup that you took before the deploy. See the restore section.
5. Read the health URL.

Success: the health URL returns `200`, and the old version shows its pages.

## Back up

Trigger: each day, and before each deploy.

1. Set a date, for example `d=$(date +%F)`.
2. Run `dc exec -T db pg_dump -U kitchentrace -Fc kitchentrace > db-$d.dump`.
3. Run `docker volume ls` and note the name of the volume that ends in `media`.
4. Run `docker run --rm -v <volume>:/data -v "$PWD":/backup alpine tar czf /backup/media-$d.tar.gz -C /data .`.
5. Copy both files to a second place.

Success: both files exist with the date in the name, and neither is empty.

## Restore

Trigger: data loss, or a rollback past a migration.
Restore into a scratch stack first. Do not restore over the live stack.

1. Start a scratch stack with a different project name, for example `docker compose -p kt-scratch -f docker-compose.prod.yml up -d db`.
2. Run `dc -p kt-scratch exec -T db pg_restore -U kitchentrace -d kitchentrace --clean --if-exists < db-<date>.dump`.
3. Run `docker run --rm -v kt-scratch_media:/data -v "$PWD":/backup alpine tar xzf /backup/media-<date>.tar.gz -C /data`.
4. Run `dc -p kt-scratch run --rm web python manage.py verify_audit_chain`.
5. If the output shows a line that starts with `ok` for each organization, switch the live stack to the restored data.

Success: `verify_audit_chain` prints `ok` for each organization, and the evidence files open.
If the command stops with `Audit chain broken`, do not switch. Treat it as a security event.

## Rotate the secret key

Trigger: a schedule, or a leak of the key.

1. Put the old key in `SECRET_KEY_FALLBACKS` in `.env`. Keep any key already there.
2. Set the new key in `SECRET_KEY`. Use 50 characters or more.
3. Run `dc up -d web scheduler`.
4. After one session limit has passed, remove the old key from `SECRET_KEY_FALLBACKS`. The limit is `KT_SESSION_IDLE_SECONDS`.
5. Run `dc up -d web scheduler` again.

Success: users keep their sessions after step 3, and the old key is gone after step 5.

## Audit chain

Trigger: each day.

1. Run `dc run --rm web python manage.py verify_audit_chain`.
2. Read the output.

Success: one line that starts with `ok` for each organization.
A failure is a security event. Keep the database as it is, copy it for study, and tell the organization admin.

## Locked account

Trigger: a user sees the lock page after five wrong passwords.

1. Wait 15 minutes. The lock ends alone.
2. To end the lock sooner, run `dc run --rm web python manage.py axes_reset_username <username>`.

Success: the user can log in with the right password.

## Lost second factor

Trigger: an `ORG_ADMIN` user lost the device with the one-time codes.

1. Another `ORG_ADMIN` opens the user list and resets the password of that user.
2. The reset removes the devices of the user and sets a temporary password.
3. The user logs in with the temporary password, sets a new password, and sets up a new device.

Success: the user has one new device and reaches the home page.

## Set up the GitHub repo

Trigger: the first release of a repo, or a new repo.
An agent cannot do these steps, because they change the repo configuration.

1. Turn on GitHub Pages with the source `GitHub Actions`.
2. Allow the workflow to write packages, and set the package visibility.
3. Protect `main` with one review and the required jobs `lint`, `test`, `types`, `e2e`, `deploy-check`, `audit`, `secrets`, `image`, and `docs`.

Success: a push to `main` that changes the documents publishes the site, and a tag that matches `v*` pushes an image to `ghcr.io`.
