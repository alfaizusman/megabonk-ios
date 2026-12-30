import unittest
from apply_features import endpoint
class TestEndpoint(unittest.TestCase):
 def test_disabled(self): self.assertEqual(endpoint("   "),"")
 def test_dedicated(self): self.assertEqual(endpoint("HTTPS://Megabonk-iOS-Leaderboard.example.workers.dev/"),"https://megabonk-ios-leaderboard.example.workers.dev")
 def test_reject(self):
  for bad in ["https://megabonk.leaderboard.gg","https://not-our-server.example","https://megabonk-ios-leaderboard.example.workers.dev/foo","https://megabonk-ios-leaderboard.example.workers.dev.evil.com","https://user@megabonk-ios-leaderboard.example.workers.dev", "http://megabonk-ios-leaderboard.example.workers.dev"]:
   with self.subTest(bad=bad),self.assertRaises(ValueError): endpoint(bad)
if __name__=="__main__":unittest.main()
