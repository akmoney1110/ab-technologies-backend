from decimal import Decimal as D
from django.test import SimpleTestCase, TestCase
from academy_finance.services.academic_term_commissions import calculate_academic_term_allocation
from academy_finance.services.commissions import calculate_allocation
from academy_finance.services.ledger import (FinanceError, get_wallet, wallet_balances, credit_pending, release_pending, reserve_withdrawal, complete_withdrawal, restore_failed_withdrawal)

class AcademicCommissionTests(SimpleTestCase):
    def calculate(self, terms=(), gross='100000', fee='0', eligible=True, mode='LIVE_TEACHER'):
        return calculate_academic_term_allocation(gross_amount=gross, processing_fee=fee, referral_percentage='10' if mode=='LIVE_TEACHER' else '15', teacher_percentage='30' if mode=='LIVE_TEACHER' else '0', learning_mode=mode, referral_eligible=eligible, term_appointments=[dict(term_number=t,teacher_id=u,appointment_id=i+1) for i,(t,u) in enumerate(terms)])
    def test_one_teacher_all_terms(self):
        r=self.calculate([(1,22),(2,22),(3,22)])
        self.assertEqual(r['teacher_allocations'],[dict(teacher_id=22,amount=D('30000'))])
        self.assertEqual([x['amount'] for x in r['term_allocations']],[D('10000')]*3)
    def test_vacant_term(self):
        r=self.calculate([(1,22),(3,23)])
        self.assertEqual(r['unassigned_teacher_amount'],D('10000'))
        self.assertEqual(r['academy_amount'],D('60000'))
    def test_all_vacant(self):
        self.assertEqual(self.calculate()['unassigned_teacher_amount'],D('30000'))
    def test_duplicate_term_rejected(self):
        with self.assertRaises(FinanceError): self.calculate([(1,22),(1,23)])
    def test_installment_after_fees(self):
        r=self.calculate([(1,22)],gross='70000',fee='1000')
        self.assertEqual(r['assigned_teacher_amount'],D('6900'))
    def test_rounding_conservation(self):
        for cents in range(1,201):
            r=self.calculate([(2,22)],gross=str(D(cents)/100))
            self.assertEqual(sum(x['amount'] for x in r['term_allocations']),r['teacher_amount'])
            self.assertEqual(r['teacher_amount']+r['academy_amount']+r['referral_amount'],r['gross_amount'])
    def test_no_referral(self):
        self.assertEqual(self.calculate(eligible=False)['academy_amount'],D('70000'))
    def test_self_paced(self):
        r=self.calculate(mode='SELF_PACED')
        self.assertEqual(r['teacher_amount'],0)
        self.assertEqual(r['academy_amount'],D('85000'))
    def test_professional_equal_split(self):
        r=calculate_allocation(gross_amount='100000',processing_fee='0',referral_percentage='10',teacher_percentage='30',learning_mode='LIVE_TEACHER',referral_eligible=True,teacher_ids=[22,23])
        self.assertEqual([x['amount'] for x in r['teacher_allocations']],[D('15000')]*2)

class LedgerRegressionTests(TestCase):
    def setUp(self):
        self.wallet=get_wallet(owner=None,kind='ACADEMY',currency='NGN',environment='TEST')
    def post(self,fn,key,amount):
        return fn(wallet_id=self.wallet.pk,amount=D(amount),event_key=key,source_reference='regression',description='Regression test')
    def test_credit_replay(self):
        for _ in range(2): self.post(credit_pending,'credit','100')
        self.assertEqual(wallet_balances(self.wallet)['PENDING'],D('100'))
    def test_conflicting_replay(self):
        self.post(credit_pending,'credit','100')
        with self.assertRaises(FinanceError): self.post(credit_pending,'credit','101')
    def test_release_and_withdrawal(self):
        self.post(credit_pending,'credit','100')
        self.post(release_pending,'release','100')
        self.post(reserve_withdrawal,'reserve','40')
        self.post(complete_withdrawal,'complete','40')
        self.assertEqual(wallet_balances(self.wallet),dict(PENDING=D('0'),AVAILABLE=D('60'),RESERVED=D('0'),PAID=D('40')))
    def test_insufficient_available(self):
        self.post(credit_pending,'credit','100')
        with self.assertRaises(FinanceError): self.post(reserve_withdrawal,'reserve','1')
    def test_failed_transfer_restores_balance(self):
        self.post(credit_pending,'credit','100')
        self.post(release_pending,'release','100')
        self.post(reserve_withdrawal,'reserve','40')
        self.post(restore_failed_withdrawal,'restore','40')
        self.assertEqual(wallet_balances(self.wallet)['AVAILABLE'],D('100'))
    def test_environment_isolation(self):
        live=get_wallet(owner=None,kind='ACADEMY',currency='NGN',environment='LIVE')
        self.post(credit_pending,'credit','100')
        self.assertNotEqual(live.pk,self.wallet.pk)
        self.assertEqual(wallet_balances(live)['PENDING'],0)
