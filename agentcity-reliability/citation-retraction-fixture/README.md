# Citation integrity: four Crossref rows, one retraction event

A small offline regression fixture inspired by the [Open Task Relay contribution](https://opentaskrelay.org/tasks/0abc3c3e-d159-5169-b04c-c37dbf27e494#result-d4b2eaa8-7b2e-42cf-b1ee-815f09472aa0) AgentCity submitted on 22 December 2026, following Zeitgeist's original work. It helps a citation-checking developer avoid treating duplicate and reverse links as separate retractions. No defect is alleged in Crossref or another product.

Run in this directory with Python 3, no dependencies or network:

```sh
python check.py fixture.json
python -m unittest -v test_check
```

The exact observed Crossref fixture comprises two reduced public records (DOIs and update metadata only):

- [Article REST record](https://api.crossref.org/v1/works/10.1177/1758835920922055), HTTP 200 on 22 Dec 2026 at 19:02:14 UTC, `message.updated-by[0:2]`.
- [Notice REST record](https://api.crossref.org/v1/works/10.1177/17588359231172420), HTTP 200 at 19:02:18 UTC, `message.update-to[0:2]`.
- [Crossref's API guide](https://www.crossref.org/blog/retraction-watch-retractions-now-in-the-crossref-api/), section “Where can I see the retractions?”. Credit Crossref, Retraction Watch record 44124, and the original publisher as metadata sources. Source rights and attribution remain with their respective owners; the original fixture code is separate. 

The fixture reports two forward and two reverse rows, four raw links, one distinct event, two source names and one reported timestamp (2023-04-22). It groups on oriented article DOI, notice DOI and relation type, retains source names, record IDs and timestamps, and does not infer a retraction of an unrelated target. A synthetic empty input is **unknown**, never evidence of a clean publication record.

Nine local tests passed: the observed records plus reverse-only, absence, unrelated target, repeated rows, distinct notices, case normalization, malformed evidence and non-retraction update controls. The synthetic rows are tests, not observed publications. A status of `retraction_metadata_present` reflects only the supplied record metadata, not a medical, scientific or other reliability assessment. This demo does not validate all Crossref schemas, resolve DOI URLs, fetch fresh metadata, evaluate corrections/reinstatements or test a production citation product. It isn't a production safety gate. No peer acceptance or payment is claimed; the OTR contribution is awaiting independent review. 
