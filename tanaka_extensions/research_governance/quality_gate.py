"""Offline advisory validation, not a cryptographic or repository permission boundary.

Run:
  python -m tanaka_extensions.research_governance.quality_gate protocol PATH
  python -m tanaka_extensions.research_governance.quality_gate finding PATH
  python -m tanaka_extensions.research_governance.quality_gate authorize PATH --registry PATH --action change_tutor_policy

Everything is read-only. Success of a machine check does not authorize code merges or real-learner deployment.
"""
import argparse
import hashlib
import json
from pathlib import Path

STUDY_TYPES = {'descriptive', 'observational', 'predictive', 'assessment_validity', 'intervention', 'systematic_review'}
FINDING_NOVELTY = {'KNOWN', 'UNCERTAIN', 'NOVEL'}
EVIDENCE_STATUSES = {'OBSERVED', 'HYPOTHESIS', 'REPRODUCED', 'NOT_VERIFIED', 'CONTESTED'}
ACTIONS = {'promote_finding', 'change_tutor_policy', 'change_marking', 'change_mastery_threshold',
           'change_learner_recommendation', 'change_assessment_blueprint', 'external_publish',
           'deploy_predictive_model', 'change_guardian_access', 'approve_isolated_experiment'}


def _is_nonempty(value):
    if isinstance(value, str):
        return bool(value.strip())
    if isinstance(value, (list, dict)):
        return len(value) > 0
    return value is not None


def validate_protocol(data):
    errors=[]
    required=('study_id','title','research_question','study_type','data_status','intended_use',
              'unit_of_analysis','denominator','data_sources','missingness_and_exclusions',
              'bias_and_confounders','alternative_explanations','analysis_plan',
              'uncertainty_plan','holdout_and_leakage_plan','reproduction_command',
              'reviewer_role','applicable_guidance')
    for key in required:
        if not _is_nonempty(data.get(key)):
            errors.append('Missing or empty '+key)
    if data.get('study_type') not in STUDY_TYPES:
        errors.append('Unsupported study_type')
    if data.get('data_status') not in {'SYNTHETIC','REAL_APPROVED','PUBLIC_NONPERSONAL'}:
        errors.append('Unspecified source data sensitivity/status')
    for entry in data.get('data_sources',[]) if isinstance(data.get('data_sources'),list) else []:
        if not isinstance(entry,dict) or not all(_is_nonempty(entry.get(k)) for k in ('name','version','sha256')):
            errors.append('Every source requires name, version and checksum/provenance token')
    if data.get('study_type')=='predictive':
        for key in ('temporal_split','baselines','calibration_plan','prospective_cutoff'):
            if not _is_nonempty(data.get(key)):
                errors.append('Predictive study missing '+key)
    if data.get('study_type')=='intervention':
        for key in ('comparison_group','primary_outcome','ethics_and_consent','intervention_fidelity'):
            if not _is_nonempty(data.get(key)):
                errors.append('Intervention study missing '+key)
    if data.get('study_type')=='assessment_validity':
        for key in ('intended_interpretation','construct_map','scoring_and_reliability','fairness_review'):
            if not _is_nonempty(data.get(key)):
                errors.append('Assessment validity study missing '+key)
    return errors


def validate_finding(data):
    errors=[]
    for key in ('finding_id','study_id','statement','novelty','evidence_status','data_status',
                'sources','independent_reproduction','uncertainty_and_limitations',
                'counter_explanations','proposed_change'):
        if not _is_nonempty(data.get(key)):
            errors.append('Missing or empty '+key)
    if data.get('novelty') not in FINDING_NOVELTY:
        errors.append('Novelty must be KNOWN, UNCERTAIN or NOVEL')
    if data.get('evidence_status') not in EVIDENCE_STATUSES:
        errors.append('Invalid evidence status')
    if data.get('proposed_change') not in ACTIONS:
        errors.append('Unsupported proposed_change')
    return errors


def finding_sha256(data):
    return hashlib.sha256(json.dumps(data,sort_keys=True,separators=(',',':'),ensure_ascii=False).encode('utf-8')).hexdigest()


def check_owner_approval(finding, registry, action):
    """Advisory check only; human review and protected Git controls remain mandatory."""
    errors=validate_finding(finding)
    if errors:
        return False, 'Invalid finding: '+ '; '.join(errors)
    if action not in ACTIONS:
        return False, 'Unknown/unauthorised action'
    if finding.get('proposed_change') != action:
        return False, 'Action differs from finding proposal'
    if finding.get('evidence_status') not in {'REPRODUCED'}:
        return False, 'Scientific evidence is not yet independently reproduced'
    if finding.get('data_status')=='SYNTHETIC' and action != 'approve_isolated_experiment':
        return False, 'Synthetic evidence cannot authorize product/learner-facing change'
    expected_hash=finding_sha256(finding)
    entries=registry.get('approvals', []) if isinstance(registry,dict) else []
    if not isinstance(entries,list):
        return False, 'Invalid owner approval registry'
    for entry in entries:
        if not isinstance(entry,dict):
            continue
        if (entry.get('finding_id')==finding.get('finding_id') and
            entry.get('finding_sha256')==expected_hash and
            entry.get('action')==action and
            entry.get('decision') in {'APPROVE_ISOLATED_EXPERIMENT','APPROVE_PRODUCT_CHANGE'} and
            entry.get('authorized_by')=='PROJECT_OWNER' and
            _is_nonempty(entry.get('owner_authorization_reference')) and
            _is_nonempty(entry.get('independent_qa_reference')) and
            _is_nonempty(entry.get('approved_scope'))):
            if action=='approve_isolated_experiment' and entry.get('decision')=='APPROVE_ISOLATED_EXPERIMENT':
                return True, 'Recorded owner approval for isolated experiment only; no merge/deploy rights'
            if action!='approve_isolated_experiment' and entry.get('decision')=='APPROVE_PRODUCT_CHANGE':
                return True, 'Owner approval record matches; independent release/merge checks still required'
    return False, 'Approval denied: no exact, owner-authorized, independently reviewed matching record'


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('command',choices=['protocol','finding','authorize'])
    parser.add_argument('path',type=Path)
    parser.add_argument('--registry',type=Path)
    parser.add_argument('--action',choices=sorted(ACTIONS))
    args=parser.parse_args(argv)
    data=json.loads(args.path.read_text(encoding='utf-8'))
    if args.command=='protocol':
        errors=validate_protocol(data)
    else:
        errors=validate_finding(data)
    if errors:
        print(json.dumps({'result':'INVALID','errors':errors},indent=2))
        return 2
    if args.command in {'protocol','finding'}:
        print(json.dumps({'result':'VALID_METADATA_ONLY','note':'Not an approval, scientific verification or standards certification'},indent=2))
        return 0
    if not args.registry or not args.action:
        parser.error('authorize requires --registry and --action')
    registry=json.loads(args.registry.read_text(encoding='utf-8'))
    ok,message=check_owner_approval(data,registry,args.action)
    print(json.dumps({'result':'APPROVAL_RECORD_MATCH' if ok else 'DENIED','note':message},indent=2))
    return 0 if ok else 3


if __name__=='__main__':
    raise SystemExit(main())
