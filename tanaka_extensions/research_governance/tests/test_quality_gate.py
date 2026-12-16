import unittest
from tanaka_extensions.research_governance.quality_gate import (
    validate_protocol, validate_finding, check_owner_approval, finding_sha256
)

FINDING={
    'finding_id':'F1','study_id':'S1','statement':'Example only','novelty':'NOVEL',
    'evidence_status':'HYPOTHESIS','data_status':'SYNTHETIC','sources':['FAKE:v1'],
    'independent_reproduction':'NOT_VERIFIED','uncertainty_and_limitations':'Synthetic only',
    'counter_explanations':['Data artifact'],'proposed_change':'change_tutor_policy'
}

class ResearchGovernanceTests(unittest.TestCase):
    def test_novel_hypothesis_denied_even_with_no_registry(self):
        ok,why=check_owner_approval(FINDING, {'approvals':[]}, 'change_tutor_policy')
        self.assertFalse(ok)
        self.assertIn('not yet independently reproduced',why)

    def test_synthetic_product_change_denied_even_with_forged_record(self):
        f={**FINDING,'evidence_status':'REPRODUCED'}
        r={'approvals':[{'finding_id':'F1','finding_sha256':finding_sha256(f),
                         'action':'change_tutor_policy','decision':'APPROVE_PRODUCT_CHANGE',
                         'authorized_by':'PROJECT_OWNER','owner_authorization_reference':'FAKE',
                         'independent_qa_reference':'FAKE','approved_scope':'FAKE'}]}
        ok,_=check_owner_approval(f,r,'change_tutor_policy')
        self.assertFalse(ok)

    def test_non_synthetic_requires_exact_owner_record(self):
        f={**FINDING,'evidence_status':'REPRODUCED','data_status':'PUBLIC_NONPERSONAL'}
        ok,_=check_owner_approval(f,{'approvals':[]},'change_tutor_policy')
        self.assertFalse(ok)
        registry={'approvals':[{'finding_id':'F1','finding_sha256':finding_sha256(f),
                              'action':'change_tutor_policy','decision':'APPROVE_PRODUCT_CHANGE',
                              'authorized_by':'PROJECT_OWNER','owner_authorization_reference':'chat-approval-001',
                              'independent_qa_reference':'qa-review-001','approved_scope':'limited test change'}]}
        self.assertTrue(check_owner_approval(f,registry,'change_tutor_policy')[0])
        self.assertFalse(check_owner_approval({**f,'statement':'changed'},registry,'change_tutor_policy')[0])
        self.assertFalse(check_owner_approval(f,registry,'change_marking')[0])

    def test_metadata_validation(self):
        self.assertIn('Missing or empty denominator',validate_protocol({'study_type':'observational'}))
        self.assertFalse(validate_finding(FINDING))
        self.assertIn('Predictive study missing temporal_split',validate_protocol({
            'study_type':'predictive'}))

if __name__=='__main__':
    unittest.main()
