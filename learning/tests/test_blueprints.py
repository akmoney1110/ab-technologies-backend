import unittest
from backend.form4_exam_blueprints import BLUEPRINTS,get_blueprint
class BlueprintTests(unittest.TestCase):
 def test_nine_distinct_engines(self):
  self.assertEqual(len({x[0] for v in BLUEPRINTS.values() for x in v}),9)
 def test_all_exams_50_marks(self):
  for level in BLUEPRINTS:
   for term in (1,2,3):
    exam=get_blueprint(level,term)
    self.assertEqual(sum(t['max_marks'] for t in exam['tasks']),50)
    self.assertEqual(len(exam['tasks']),5)
if __name__=='__main__':unittest.main()
