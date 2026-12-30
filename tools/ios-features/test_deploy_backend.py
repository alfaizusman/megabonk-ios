import json,unittest
from unittest.mock import Mock
from deploy_backend import configure,database_id,DB_NAME,PLACEHOLDER,confirmed_subdomain,ServiceHttpError
UUID='12345678-0000-4000-8000-123456789abc'
class TestDeploy(unittest.TestCase):
 def setUp(self):
  self.config=dict(name=DB_NAME,workers_dev=True,d1_databases=[dict(binding='DB',database_name=DB_NAME,database_id=PLACEHOLDER)])
 def test_exact_existing(self):
  self.assertEqual(database_id([{'name':'other','uuid':UUID},{'name':DB_NAME,'uuid':UUID}]),UUID)
 def test_missing(self): self.assertIsNone(database_id([{'name':'other','uuid':UUID}]))
 def test_unexpected(self):
  with self.assertRaises(ValueError):database_id([{'name':DB_NAME,'uuid':UUID},{'name':DB_NAME,'uuid':UUID}])
  with self.assertRaises(ValueError):database_id([{'name':DB_NAME,'uuid':'wrong'}])
 def test_config(self):
  v=json.loads(configure(json.dumps(self.config),UUID));self.assertEqual(v['d1_databases'][0]['database_id'],UUID)
 def test_reject_existing_binding(self):
  self.config['d1_databases'][0]['database_id']=UUID
  with self.assertRaises(ValueError):configure(json.dumps(self.config),UUID)
 def test_reject_other_services(self):
  self.config['routes']=['example.com']
  with self.assertRaises(ValueError):configure(json.dumps(self.config),UUID)
 def test_discovery_matches(self):
  api=Mock(return_value={'subdomain':'example'})
  self.assertEqual(confirmed_subdomain(api,'account','token','example.workers.dev'),'example')
  api.assert_called_once_with('account','token','GET','/workers/subdomain')
 def test_404_fallback(self):
  api=Mock(side_effect=ServiceHttpError(404))
  self.assertEqual(confirmed_subdomain(api,'account','token','example'),'example')
  with self.assertRaises(ServiceHttpError):confirmed_subdomain(api,'account','token','')
 def test_no_fallback_auth_error(self):
  for status in (401,403,500):
   with self.subTest(status=status),self.assertRaises(ServiceHttpError):confirmed_subdomain(Mock(side_effect=ServiceHttpError(status)),'account','token','example')
 def test_mismatched_or_invalid(self):
  with self.assertRaises(ValueError):confirmed_subdomain(Mock(return_value={'subdomain':'other'}),'account','token','example')
  with self.assertRaises(ValueError):confirmed_subdomain(Mock(),'account','token','https://other.example')
if __name__=='__main__': unittest.main()
