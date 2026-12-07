# Phase 1 - Task Management Design and Planning

## 1. Problem
People track tasks in their head or in scattered notes, so they cannot see *what* is overdue, *which* work
gets finished and *when* they are productive. This system records tasks with enough structure
(category, priority, dates, time estimates) to answer those questions with data.

## 2. Task flow
```
 add task -> Pending -> (update) In Progress -> complete -> Completed
     |          |                                   |
     v          v                                   v
 validate   urgency ranking ("next up")      completed_date + actual_minutes
     \__________ save to CSV (atomic) __________/
                        |
          Pandas analysis -> metrics, insights, charts
```
Every write path: **validate -> change in memory -> atomic save**. Invalid input raises a typed exception,
leaves data untouched, and is shown as a readable message.

## 3. Task fields
| Field | Type / rule | Why it exists |
|---|---|---|
| id | auto int, never reused while max exists | unique reference |
| title | 1-80 chars, whitespace normalised | what to do |
| description | 0-300 chars | context, searchable |
| category | Study / Work / Personal / Health / Finance / Other | analysis by life area |
| priority | Low / Medium / High / Critical | urgency ranking, priority analysis |
| status | Pending / In Progress / Completed | progress state |
| created_date | YYYY-MM-DD (default today) | trend, days-to-complete |
| due_date | YYYY-MM-DD, >= created_date | overdue + on-time metrics |
| completed_date | blank unless Completed, >= created_date | completion trend |
| est_minutes / actual_minutes | whole number 0-1440 or blank | estimate-accuracy analysis |

## 4. Category logic
Six fixed categories keep analysis comparable (free text would fragment "work"/"Work"/"office").
Input is case-insensitive and stored in canonical form. "Other" is the catch-all.

## 5. Priority rules
Urgency score = **priority weight x 10** (Low 1 ... Critical 4) **+ deadline pressure**:
overdue +30, due today +20, within 3 days +10, within 7 days +5. "Next up" lists open tasks by descending
score, so a Medium task that is overdue (50) outranks a Critical task due next month (40).

## 6. Storage method
CSV (`data/tasks.csv`) - human-readable, opens in Excel, loads directly into Pandas. Writes are atomic
(temp file + `os.replace`) so a crash cannot corrupt the file. A missing file means an empty database;
a file with wrong columns raises `StorageError`. JSON export/import is provided for portability.

## 7. Expected outputs
Console tables (list/search/next), a metrics report, 5 PNG charts (weekly trend, category completion,
status by priority, weekday pattern, estimate vs actual), text insights, and a short written report.

## 8. Architecture
config -> exceptions -> validators -> storage -> manager -> analytics -> cli -> main. Each layer depends only on
the ones before it, so validation, storage and analytics are testable without the UI.
