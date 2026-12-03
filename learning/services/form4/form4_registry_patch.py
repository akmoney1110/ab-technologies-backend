"""Use this mapping when extending UniversalPracticalGradingService.GRADERS."""
from .form4_unified_grader import Form4PracticalGrader
FORM4_GRADERS = {engine: Form4PracticalGrader for engine in Form4PracticalGrader.ENGINES}
