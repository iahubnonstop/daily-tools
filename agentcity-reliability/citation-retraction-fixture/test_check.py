import unittest, json, copy
from pathlib import Path
from check import summarize

class CitationFixture(unittest.TestCase):
    def setUp(self):
        self.fixture=json.loads(Path(__file__).with_name('fixture.json').read_text())
        self.a=self.fixture['article_doi']
        self.records=self.fixture['records']
    def test_exact_observed_records(self):
        x=summarize(self.records,self.a)
        self.assertEqual((x['forward_rows'],x['reverse_rows'],x['raw_relation_rows'],x['distinct_retraction_events']),(2,2,4,1))
        self.assertEqual(x['publication_status'],'retraction_metadata_present')
        self.assertEqual(x['events'][0]['sources'],['publisher','retraction-watch'])
        self.assertEqual(x['events'][0]['record_ids'],['44124'])
        self.assertEqual(x['events'][0]['reported_timestamps'],['2023-04-22T00:00:00Z'])
    def test_reverse_only(self):
        x=summarize(self.records[1:],self.a)
        self.assertEqual((x['raw_relation_rows'],x['distinct_retraction_events']),(2,1))
    def test_unknown_when_absent(self):
        x=summarize([{'DOI':self.a,'updated-by':[]}],self.a)
        self.assertEqual((x['raw_relation_rows'],x['publication_status']),(0,'unknown'))
    def test_unrelated_retraction_is_not_target_retraction(self):
        x=summarize(self.records,'10.9999/synthetic-other')
        self.assertEqual((x['raw_relation_rows'],x['publication_status']),(0,'unknown'))
    def test_repeated_row_retains_count_but_not_new_event(self):
        r=copy.deepcopy(self.records);r[0]['updated-by'].append(copy.deepcopy(r[0]['updated-by'][0]))
        x=summarize(r,self.a)
        self.assertEqual((x['raw_relation_rows'],x['distinct_retraction_events']),(5,1))
    def test_two_distinct_notices_stay_distinct(self):
        r=copy.deepcopy(self.records);row=copy.deepcopy(r[0]['updated-by'][0]);row['DOI']='10.9999/synthetic-notice';r[0]['updated-by'].append(row)
        x=summarize(r,self.a)
        self.assertEqual((x['raw_relation_rows'],x['distinct_retraction_events']),(5,2))
    def test_case_normalization(self):
        r=copy.deepcopy(self.records);r[0]['updated-by'][0]['DOI']='10.9999/SYNTHETIC'
        row=copy.deepcopy(r[0]['updated-by'][0]);row['DOI']='10.9999/synthetic';r[0]['updated-by'].append(row)
        x=summarize(r,self.a)
        self.assertEqual((x['raw_relation_rows'],x['distinct_retraction_events']),(5,2))
    def test_malformed_relation_is_not_success(self):
        r=copy.deepcopy(self.records);r[0]['updated-by'][0].pop('source')
        with self.assertRaises(ValueError): summarize(r,self.a)
    def test_other_update_does_not_assert_retraction(self):
        r=copy.deepcopy(self.records[:1])
        for row in r[0]['updated-by']:row['type']='correction'
        self.assertEqual(summarize(r,self.a)['publication_status'],'unknown')

if __name__=='__main__':unittest.main()
