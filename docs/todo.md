# To-do list

✅ done · ⏸️ later. Each item says what changes, so it can be started without reading old discussions.

## 1. Demo site

A public site where companies try the app themselves. How it works: [demo.md](demo.md).

- ✅ 12 of the institute's jobs with their skills and questions, and 20 made-up employees. The institute's name and job descriptions are left out.
- ✅ "Try as HR" and "Try as employee", in English and Arabic.
- ✅ Nightly reset, sample CVs only, a daily limit on new AI requests, risky actions off.
- ✅ Test server on Azure: the demo open to anyone with the link, and the main version with a login.
- ⏸️ The prepared gap reports and course suggestions (`build_demo.py reports`). Needs Gemini.
- ⏸️ **Still needed:** the institute's written permission, because its jobs, questions and course titles are used. Then a paid server (AWS), a domain, its own Gemini key and a lawyer's check of the privacy policy and terms.
- ⏸️ For seriously interested companies: a private trial copy for about 14 days.

## 2. Several companies on one server ⏸️

The first step is done: `deploy/server/` runs two copies behind one shared Caddy on the test server.

Start when the demo or a second company needs it. Decision: one shared server, but every company keeps its **own app copy, database and passwords**, on a subdomain of one domain (`port.yourapp.com`, `companyb.yourapp.com`).

Why a change is needed: today every copy wants the server's web ports (80 and 443) for itself. One shared Caddy will take the ports and send each visitor to the right company.

| Part | Change |
|---|---|
| `deploy/server/` | New folder: one shared Caddy with one line per company |
| `docker-compose.yml` | Small edit: a project name per company, and no ports 80/443 when the shared Caddy is used |
| Backend, frontend, database design | None |

- One company per server keeps working, for large companies or contracts that require it.
- If the shared server fails, all its companies go down together, so do item 3 first.
- Measure memory under real use before deciding how many companies fit on one server (about 235 MB per copy in a light test).

## 3. Backups and monitoring ⏸️

**Required before any real employee data is entered.**

- **Nightly backup:** a small container saves the database at 2:00, checks that the file is readable and keeps 14 days.
- **Copy outside the server:** it holds employee data, so the company chooses the place.
- **`/health` address** that also checks the database. Today `/api/` answers "OK" even when the database is stopped.
- **Monitor container with Telegram alerts:** app or database failing 3 checks in a row, no good backup in 26 hours, disk almost full. One message when a problem starts and one when it ends; never employee data. The bot token goes in the server's `.env`, never in git.
- **Outside check** (for example UptimeRobot) for when the whole server is down.

## 4. Critical skills ✅

Today a missing safety skill counts the same as any other essential skill: an electrician without health and safety procedures still scores 70.

- HR marks a few skills per position as **Critical**; the company chooses them.
- An employee who is missing a critical skill, or is below its required level, gets a red alert in the gap report, the PDF and the employee list, whatever the score. An amber one appears when the last test didn't confirm the skill, or when only the AI found it under another name.
- The alerts are calculated from the current skills, so they need no new analysis.
- The score itself doesn't change.
- ⏸️ The institute chooses its critical skills; nothing is marked until then.

## 5. PDF report ✅

A "Download PDF report" button on the gap analysis page that creates a formal, formatted report from the employee's **last saved analysis**.

- Contents: company name, employee, position and date; readiness score and label (with the reason when it is limited); summary; matched skills and gaps; improvement steps; course suggestions; soft skills section with its own score; the note about using the results together with the manager's judgement.
- Uses the saved report, so it needs no new AI call and the PDF always matches the screen.
- If the skills changed after the last analysis, say so and offer to run it again first.
- HR only, in English or Arabic (the language of the website), with signature lines for HR and the manager.
- ⏸️ Company logo in the header.

## 6. Arabic

- ✅ Website, right-to-left layout, language button (English is the default)
- ✅ Job titles, departments, skill names, gap reports and course advice
- ✅ All 120 soft skills situations
- ✅ Test questions of all 184 institute jobs. Questions of the "English language" skill stay in English on purpose.
- ⏸️ Review by a fluent Arabic speaker, and of the test questions by the institute's experts, before real employees take the test in Arabic.

## 7. Questions and Arabic for new jobs and skills ✅

How it works: [assessment.md](assessment.md#questions-for-new-skills).

- ✅ Write the missing questions in the background when HR adds a job or a skill, in English and Arabic (Gemini).
- ✅ Translate the new job title and skill names too.
- ✅ Check them automatically (one right answer, numbers, answer length, same meaning in both languages) and mark them "new" until HR approves them.
- ✅ Show HR which skills have no questions yet, and why (for example when Gemini's limit is reached).

## 8. Smaller items ⏸️

- Let HR correct the wording of a new question or of an Arabic name. Today HR can only delete a question.
- Review of the 120 soft skills situations by 3 to 5 HR experts ([how](soft-skills.md#validation)). Needed before calling the test "validated".
- Login links for many employees at once.
- "Similar" skill matches that HR confirms or rejects ("financial reporting" and "financial analysis").
- Rewrite curated questions where the longest option gives the answer away.
- Check the answers and calculations of the older curated questions that the institute's jobs don't use, before a client with technical jobs relies on them. Some wrong answers were found and fixed in them.

## 9. AI in production ⏸️

**Required before any real employee data is entered:**

- **Paid Gemini API** (billing on the API key, not the Gemini app subscription). Google generally uses free-plan data to improve its products.
- **Legal check with a lawyer:** Egypt's data protection law has been fully enforced since about 1 November 2026. Sending personal data abroad generally needs a licence or permit, and usually consent. This applies to every foreign AI provider.
- ✅ **Personal details are removed from CVs before they are sent to the AI.** The server finds the name, email and phone, HR confirms them, and the AI only gets the rest. HR can see that text first and hide more words.
  - Limits: employer, job title and dates can still point to a person; some details can slip through; scanned CVs can't be read.
  - Only English CVs can be imported.
- ✅ **The gap analysis no longer sends the company's name** to the AI, only the industry, job title and skills.
- ✅ **PyMuPDF was replaced** by pypdfium2 (BSD / Apache licence), so its AGPL licence no longer applies.

**Before launch:**

- Compare 2 or 3 models (Gemini, Claude, OpenAI) on the same 20 CVs and Arabic questions: accuracy, Arabic, price, speed.
- Add a second provider that takes over when the first is overloaded. Gemini was, often, on 30 December 2026.
