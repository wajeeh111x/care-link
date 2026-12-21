# CareLink specialist research pilot

This is an optional experiment for synthetic images. No chart writes or diagnostic decisions.
Existing Groq appearance checks use separate consent. No database migration is needed.

1. From the repository root with API dependencies active run
   `python apps/api/scripts/check_specialists.py`. It reads public metadata only.
   Review the printed labels against each model card. Leave any failing or uncertain model
   disabled by omitting its revision on both systems. Start with FRACTURE_REVISION.
2. Check https://huggingface.co/docs/hub/spaces-zerogpu for account eligibility.
   Create a Gradio Space with free ZeroGPU only. If unavailable, stop. No paid fallback.
   Copy only the three files inside cloud/specialists to the Space root. Never deploy the
   API project, environment files or keys there. Keep torch and spaces out of Vercel.
3. In the Space settings put a fresh random 32-byte or longer secret from a password manager
   into SPECIALIST_SECRET. Set FRACTURE_REVISION and/or LESION_REVISION as variables using
   the reviewed full commit hashes. Wait for startup. Verify /gradio_api/openapi.json
   exposes classify. Confirm its direct hostname ends in .hf.space.
4. On a CareLink preview backend configure the same secret and reviewed revisions.
   Set SPECIALIST_FREE_SPACE to the verified Space subdomain only (example owner-carelink).
   This setting explicitly opts in to free hosting. It cannot enforce provider billing.
   Never put any of these secrets into frontend code. Redeploy both preview services.
5. Test a verified orthopedist with a synthetic radiograph, then a verified dermatologist
   with a synthetic dermoscopic image. Verify the matching model ID, revision, two or seven
   scores, reset after removal and refusal of a cross-specialty request. Confirm messages
   and Groq preview still work. Check timeouts, queue delays and quota before production.
   The local burst guard is per process. Shared quota and cold starts can interrupt calls.
6. To disable, remove SPECIALIST_FREE_SPACE and redeploy the API. Disable the Space too.

CareLink re-encodes images to remove metadata, but visible text remains. No patient data,
including screenshots containing identifiers. Public hosting may retain inputs or outputs.
Signed requests restrict use of the worker. Do not treat a public Space as private storage.
The highest score is neither a diagnosis nor calibrated risk. No clinical validation was done.
