from collections import Counter

from django.core.management.base import BaseCommand
from django.db import transaction

from learning.faculty_assessment_models import (
    FacultyAssessment,
    FacultyAssessmentQuestion,
)

from learning.services.faculty_assessment_engine import (
    question_pool_status,
)


BANK = {
    "REASONING": """
What is the next number: 2, 6, 12, 20, 30?|42|40|36|48
What is the next number: 3, 9, 27, 81?|243|162|108|324
What is the next number: 100, 81, 64, 49?|36|25|40|42
What is the next number: 1, 1, 2, 3, 5, 8?|13|11|15|16
What is the next number: 4, 7, 13, 25?|49|37|50|48
What is the next number: 2, 5, 10, 17, 26?|37|35|39|42
What is the next number: 64, 32, 16, 8?|4|2|6|0
What is the next number: 5, 10, 20, 40?|80|60|100|45
All routers are network devices. Which conclusion must be true?|Every router is a network device|Every network device is a router|Every router is wireless|No router uses cables
No expired accounts are active. Account X is expired. What follows?|Account X is not active|Account X is active|Account X is deleted|Account X is a teacher account
If every approved applicant is verified and Ada is approved, what follows?|Ada is verified|Ada passed every examination|Ada is an administrator|Ada is unverified
Some teachers are programmers. What must be true?|At least one teacher is a programmer|All teachers are programmers|All programmers are teachers|No teacher teaches hardware
A is taller than B. B is taller than C. Who is shortest?|C|A|B|Cannot be determined
A task must finish before B, and B before C. Which order is valid?|A B C|C A B|B C A|A C B
Five identical machines complete five tasks in five minutes. How long do ten identical machines take to complete ten tasks?|Five minutes|Ten minutes|Two minutes|Twenty minutes
A class has 40 students. 25 percent are absent. How many are present?|30|10|25|35
A candidate answers 35 of 50 questions correctly. What percentage is correct?|70 percent|65 percent|75 percent|80 percent
Three consecutive integers sum to 36. What is the middle integer?|12|11|13|10
A course costs 100 units and receives a 20 percent discount. What is the new price?|80 units|90 units|120 units|70 units
If today is Wednesday, what day will it be in ten days?|Saturday|Friday|Sunday|Monday
Which item does not belong: keyboard, mouse, scanner, monitor?|Monitor|Keyboard|Mouse|Scanner
Which item does not belong: Python, Java, Linux, JavaScript?|Linux|Python|Java|JavaScript
If a valid password is required for access and a password is invalid, what follows?|Access must not be granted|Access must be granted|The account must be deleted|The password must be published
A student has 80 marks out of 100 and another has 40 out of 50. How do their percentages compare?|They are equal|The first is higher|The second is higher|They cannot be compared
A meeting begins at 09:45 and lasts 90 minutes. When does it finish?|11:15|10:45|11:30|10:15
A box contains only red and blue balls. If a selected ball is not red, what color is it?|Blue|Green|Red|Unknown
Which number is the odd one out: 4, 9, 16, 20, 25?|20|4|9|25
If 8 workers share 120 identical items equally, how many does each receive?|15|12|20|16
A file doubles in size from 5 MB three times. What is its final size?|40 MB|15 MB|20 MB|80 MB
A conclusion is based on insufficient evidence. What is the most logical response?|Seek additional evidence|Accept it immediately|Reject all available evidence|Treat the conclusion as a proven fact
""",

    "TEACHING": """
What should a teacher establish before planning a lesson?|Clear learning objectives|The final examination answers|A punishment schedule|A fixed lecture length
What is the primary purpose of formative assessment?|Identify learning gaps during instruction|Rank teachers by salary|Issue final certificates|Replace all instruction
A student cannot understand an explanation. What should the teacher do first?|Identify the difficulty and adapt the explanation|Repeat the same words more loudly|Ignore the student|End the lesson
What is scaffolding in education?|Providing temporary support as competence develops|Giving permanent answers|Removing all learning support|Avoiding challenging topics
What is the best way to introduce an unfamiliar technical concept?|Connect it to familiar knowledge and examples|Begin with unexplained jargon|Assign an advanced examination|Require memorization without context
What should a practical demonstration include?|Clear steps and an explanation of their purpose|Only the final result|Unrelated information|Deliberately omitted safety steps
Which method best checks individual understanding?|Ask learners to explain or apply the concept|Ask whether everyone agrees|Count attendance only|Measure lesson duration
What is differentiated instruction?|Adapting teaching to different learning needs|Giving every learner a different qualification|Ignoring struggling learners|Removing common objectives
What makes feedback constructive?|Specific guidance for improvement|Personal criticism|Public embarrassment|Unexplained marks
What should a teacher do when students have different prior knowledge?|Assess their starting points and provide appropriate support|Assume identical knowledge|Teach only advanced students|Remove all assessments
Which activity promotes active learning?|Solving a relevant problem|Copying text without reflection|Listening without participation|Memorizing attendance records
What is the purpose of a diagnostic assessment?|Identify existing knowledge and misconceptions|Issue a graduation certificate|Replace all lessons|Determine teacher salaries
What should a lesson summary emphasize?|Key concepts and learning outcomes|Unrelated future topics|Administrative passwords|Only the lesson duration
What is a measurable learning objective?|Identify three computer components and explain their functions|Understand everything about technology|Become excellent someday|Enjoy every lesson
When should a teacher introduce advanced material?|After checking prerequisite understanding|Before introducing foundations|Only after final certification|Whenever the textbook is longest
What is an effective response to repeated student errors?|Identify the pattern and address the misconception|Ignore the errors|Reduce marks without explanation|Remove the student immediately
Which assessment best measures application of knowledge?|A realistic problem requiring the learned concept|A question about the teacher's name|Attendance alone|A random unrelated question
Why should teachers use examples and non-examples?|Clarify the boundaries of a concept|Increase lesson length unnecessarily|Avoid explaining definitions|Replace learning objectives
What is retrieval practice?|Recalling previously learned information from memory|Copying answers from a screen|Reading attendance lists|Deleting previous notes
What is the purpose of spaced practice?|Strengthen retention through practice over time|Complete every lesson in one session|Avoid revisiting concepts|Reduce opportunities for feedback
Which approach supports independent learning?|Gradually reduce support as competence improves|Provide every answer permanently|Prevent learners from experimenting|Require teacher approval for every thought
How should a teacher respond to a relevant unexpected question?|Address it accurately or arrange a reliable follow-up|Punish the question|Invent an answer|Ignore the learner
What is the best way to teach troubleshooting?|Demonstrate systematic diagnosis and verification|Encourage random component replacement|Always reinstall the system first|Avoid explaining causes
Why should assessments align with learning objectives?|To measure the intended knowledge and skills|To make examinations unpredictable|To increase failure rates|To avoid curriculum planning
What is peer learning?|Students supporting one another's understanding|Students secretly sharing examination answers|Teachers avoiding instruction|Replacing all individual assessments
How should a teacher manage a complex topic?|Divide it into connected manageable steps|Present every detail simultaneously|Skip all foundational concepts|Remove examples
What should a teacher do after discovering a widespread misconception?|Reteach the concept using a different approach|Continue without addressing it|Blame the entire class|Cancel all future lessons
Which approach improves learner motivation?|Show meaningful progress and practical relevance|Use constant threats|Compare learners publicly|Withhold all feedback
What is the purpose of a lesson recap?|Reinforce essential concepts and identify remaining gaps|Introduce unrelated examinations|Repeat every word mechanically|Replace the next lesson
What should guide a teacher's choice of instructional method?|Learning objectives and learner needs|Personal preference alone|The longest available presentation|The most expensive equipment
""",

    "COMMUNICATION": """
What is active listening?|Paying attention and checking understanding|Interrupting frequently|Ignoring questions|Preparing criticism while others speak
What makes technical communication effective?|Clear accurate language suited to the audience|Maximum use of jargon|Unnecessarily long explanations|Avoiding examples
How should a teacher explain an acronym to beginners?|State its full meaning and explain its purpose|Assume everyone knows it|Use additional unexplained acronyms|Avoid defining it
Which question best encourages explanation?|How does this component perform its function?|Is this correct?|Are you present?|Did you open the page?
What should a teacher do when instructions are misunderstood?|Clarify the instructions and confirm understanding|Blame the learner|Repeat unclear instructions unchanged|Cancel the activity
Which communication method is appropriate for sensitive student feedback?|A private professional conversation|A public social media post|An anonymous insult|A public ranking
What is the purpose of paraphrasing a student's question?|Confirm the intended meaning|Change the subject|Mock the student|Avoid answering
How should written instructions be organized?|In a logical sequence with clear actions|In random order|Without punctuation|Using unexplained abbreviations only
What should a teacher do before answering an ambiguous question?|Ask for clarification|Guess the intended meaning|Ignore the question|Invent missing information
What is an appropriate response when a teacher does not know an answer?|Acknowledge uncertainty and verify the information|Provide a fabricated answer|Criticize the question|Claim the question is impossible
What helps international learners understand instructions?|Plain language and clear examples|Unexplained local slang|Culture-specific jokes only|Complex vocabulary without definitions
What should a teacher avoid when correcting a learner?|Personal insults|Specific explanations|Respectful language|Practical guidance
What is the purpose of a visual diagram?|Support understanding of relationships or processes|Replace every explanation|Decorate unrelated material|Hide important information
How should a teacher respond to a student complaint?|Listen objectively and follow appropriate procedures|Retaliate immediately|Publish private messages|Dismiss every concern
Which instruction is most precise?|Save the file as main.py in the project folder|Put it somewhere|Do the usual thing|Save whatever you want
What makes an explanation coherent?|Ideas connected in a logical order|Unrelated facts presented randomly|Repeated contradictions|Unexplained changes of subject
Why should a teacher allow time for responses?|Learners may need time to process information|To avoid teaching entirely|To prevent participation|To discourage questions
How should a teacher handle disagreement in class?|Encourage respectful evidence-based discussion|Demand personal agreement|Insult opposing views|Ignore all evidence
What is the best way to confirm that instructions were understood?|Ask the learner to restate or demonstrate the task|Assume silence means understanding|Count the number of words spoken|Ask unrelated questions
What is appropriate when communicating an official deadline?|State the exact date time and relevant time zone|Use vague expressions only|Change it without notice|Tell different students conflicting dates
""",

    "ETHICS": """
What should a teacher do with confidential student records?|Protect them and use authorized systems|Publish them online|Share them with friends|Store them in public folders
What is academic integrity?|Honest and responsible academic conduct|Sharing examination answers secretly|Changing grades for favors|Claiming another person's work
A student offers money for a higher grade. What should the teacher do?|Refuse and follow institutional reporting procedures|Accept privately|Negotiate a larger payment|Increase the grade
How should grading decisions be made?|Using consistent published criteria|According to personal friendships|According to nationality|According to gifts received
What should a teacher do after discovering a grading error?|Correct it through the authorized process|Hide the mistake|Delete all student records|Blame the student
What is an appropriate professional boundary?|Maintain respectful educational relationships|Demand personal favors|Share confidential student information|Use authority for personal benefit
What should a teacher do when a conflict of interest arises?|Disclose it and follow institutional policy|Conceal it|Exploit it|Ignore all procedures
How should copyrighted teaching resources be used?|With appropriate permission or lawful authorization|Copy and sell them without permission|Remove ownership information|Claim all resources as original
What is the appropriate response to suspected examination cheating?|Document the concern and follow established procedures|Publicly humiliate the student|Assign arbitrary punishment|Ignore every incident
How should teachers treat students from different backgrounds?|Fairly and respectfully|According to stereotypes|According to personal preference|According to financial status
What should a teacher do with their account password?|Keep it secure and private|Share it with students|Publish it in class notes|Use a public shared account
What is appropriate when using student work as a public example?|Obtain required permission and protect personal information|Publish it with private details|Claim ownership of it|Ignore institutional policy
What should a teacher do when unable to attend a scheduled class?|Notify the academy promptly and follow rescheduling procedures|Disappear without notice|Mark the class completed falsely|Ask students to conceal the absence
What should guide the use of academy resources?|Authorized educational purposes|Personal exploitation|Unauthorized resale|Unrestricted sharing of credentials
How should a teacher respond to harassment?|Follow safeguarding and reporting procedures|Encourage retaliation|Ignore credible concerns|Publicize confidential reports
What is the ethical response to inaccurate teaching material?|Verify and correct the information|Continue teaching known errors|Conceal the evidence|Punish students who identify errors
What should a teacher do before recording a live classroom?|Follow institutional policy and applicable consent requirements|Record secretly for personal use|Publish recordings without authorization|Ignore participant privacy
What is professional accountability?|Taking responsibility for decisions and duties|Avoiding responsibility for errors|Blaming students for every problem|Concealing misconduct
How should examination answer keys be handled?|Restrict access to authorized personnel|Distribute them before examinations|Store them publicly|Sell them to applicants
What should a teacher do when facing a serious safety concern?|Prioritize safety and follow appropriate reporting procedures|Ignore the risk|Encourage unsafe experimentation|Conceal the concern
""",
}


class Command(BaseCommand):

    help = "Install the general faculty objective question bank."

    @transaction.atomic
    def handle(self, *args, **options):

        assessment = FacultyAssessment.objects.select_for_update().get(
            assessment_type="GENERAL",
            academic_term=None,
            professional_course=None,
        )

        created = 0
        existing = 0
        counts = Counter()

        for category, content in BANK.items():

            for line in content.strip().splitlines():

                question, correct, wrong1, wrong2, wrong3 = [
                    value.strip()
                    for value in line.split("|")
                ]

                counts[category] += 1

                if assessment.questions.filter(
                    question=question
                ).exists():

                    existing += 1
                    continue

                item = FacultyAssessmentQuestion(
                    assessment=assessment,
                    category=category,
                    difficulty="INTERMEDIATE",
                    question=question,
                    option_a=correct,
                    option_b=wrong1,
                    option_c=wrong2,
                    option_d=wrong3,
                    correct_option="A",
                    is_active=True,
                )

                item.full_clean()
                item.save()

                created += 1

        assert sum(counts.values()) == 100

        pool = question_pool_status(assessment)

        self.stdout.write(
            self.style.SUCCESS(
                "General faculty question bank installed."
            )
        )

        print("Created:", created)
        print("Existing:", existing)

        for category, count in counts.items():
            print(category, count)

        print("Question pool:", pool)
        print("Published:", assessment.is_published)
