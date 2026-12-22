"""Small offline regression fixture, not a complete publication integrity checker."""
import json
import re
import sys
from pathlib import Path

def doi(value):
    if not isinstance(value, str) or not re.fullmatch(r'10\.\d{4,9}/\S+', value, flags=re.ASCII):
        raise ValueError('Expected bare DOI, without URL or whitespace')
    return value.lower()

def summarize(records, target):
    """Count only Crossref retraction rows concerning target; preserve distinct evidence."""
    target = doi(target)
    if not isinstance(records, list):
        raise ValueError('Records must be an array')
    events = {}
    counts = {'forward_rows': 0, 'reverse_rows': 0}
    for record in records:
        if not isinstance(record, dict):
            raise ValueError('Expected record object')
        current = doi(record.get('DOI'))
        for field, direction in [('updated-by','forward_rows'),('update-to','reverse_rows')]:
            rows = record.get(field)
            if rows is None:
                rows = []
            if not isinstance(rows, list):
                raise ValueError('Expected relation array')
            for row in rows:
                if not isinstance(row, dict):
                    raise ValueError('Expected relation object')
                if row.get('type') != 'retraction':
                    continue
                other = doi(row.get('DOI'))
                article, notice = (current, other) if field == 'updated-by' else (other, current)
                if article != target:
                    continue
                if article == notice:
                    raise ValueError('Retraction relation points to the same DOI')
                source = row.get('source')
                timestamp = row.get('updated', {}).get('date-time')
                if not isinstance(source, str) or not source or not isinstance(timestamp, str) or not timestamp:
                    raise ValueError('Observed retraction row missing source or timestamp')
                counts[direction] += 1
                grouped = events.setdefault((article, notice, 'retraction'), {'sources':set(),'reported_timestamps':set(),'record_ids':set()})
                grouped['sources'].add(source)
                grouped['reported_timestamps'].add(timestamp)
                if row.get('record-id') is not None:
                    if not isinstance(row['record-id'], (str,int)) or isinstance(row['record-id'], bool):
                        raise ValueError('Invalid record identifier')
                    grouped['record_ids'].add(str(row['record-id']))
    return {'publication_status':'retraction_metadata_present' if events else 'unknown',
            **counts,'raw_relation_rows':sum(counts.values()),'distinct_retraction_events':len(events),
            'events':[{'article':key[0],'notice':key[1],'relation':key[2],
                       **{name:sorted(values) for name,values in event.items()}}
                      for key,event in sorted(events.items())]}

if __name__ == '__main__':
    data=json.loads(Path(sys.argv[1] if len(sys.argv)>1 else Path(__file__).with_name('fixture.json')).read_text())
    print(json.dumps(summarize(data['records'],data['article_doi']),indent=2))
