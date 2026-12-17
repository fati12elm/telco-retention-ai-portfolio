from pathlib import Path
import joblib
import numpy as np
import pandas as pd
import pytest
from fastapi.testclient import TestClient
from api.main import create_app
from src.common import CAT, FEATURES, config
from src.prepare import prepare
from src.train import train
from src.evaluate import evaluate
from src.campaign import campaign
from src.monitor import drift_report
from scripts.latency import SAMPLE

@pytest.fixture(scope='session')
def pipeline(tmp_path_factory):
    # Synthetic fixture only; never used as an academic result or production dataset.
    root=tmp_path_factory.mktemp('synthetic_fixture'); rng=np.random.default_rng(42); n=500
    df=pd.DataFrame({'customerID':[f'test-{i}' for i in range(n)],'gender':rng.choice(['Female','Male'],n),'tenure':rng.integers(0,73,n),'MonthlyCharges':rng.uniform(20,120,n)})
    df['TotalCharges']=df.tenure*df.MonthlyCharges
    for col,values in CAT.items(): df[col]=rng.choice(values,n)
    risk=1/(1+np.exp(-(-1.8+2*(df.Contract=='Month-to-month')+1.5*(df.tenure<12))))
    df['Churn']=np.where(rng.random(n)<risk,'Yes','No'); raw=root/'synthetic.csv'; df.to_csv(raw,index=False)
    parts=prepare(raw,root/'processed'); bundle,ranked=train(root/'processed',root,track=False,use_automl=False)
    bundle['version']='test-fixture'; joblib.dump(bundle,root/'active.joblib'); report=evaluate(bundle,parts[2],root)
    return root,parts,bundle,ranked,report

@pytest.fixture
def client(pipeline):
    root,*_=pipeline
    with TestClient(create_app(root/'active.joblib','test-secret',root/'monitor.json')) as c: yield c

H={'X-API-Key':'test-secret'}

def test_splits(pipeline):
    _,(tr,va,te),*_=pipeline
    assert (len(tr),len(va),len(te))==(300,100,100)
    assert not set(tr.customerID)&set(te.customerID) and not set(tr.customerID)&set(va.customerID) and not set(va.customerID)&set(te.customerID)

def test_training_and_evaluation(pipeline):
    _,_,bundle,ranked,report=pipeline
    assert len(ranked)==16 and bundle['name']!='baseline_dummy'
    assert 0<=report['metrics']['average_precision']<=1
    assert len(report['global_explanation'])==len(FEATURES) and len(report['fairness']['gender']['groups'])==2

def test_health(client): assert client.get('/health').json()['model_version']=='test-fixture'
def test_auth(client):
    assert client.post('/v1/predict',json=SAMPLE).status_code==401
    assert client.post('/v1/predict',json=SAMPLE,headers={'X-API-Key':'wrong'}).status_code==401

def test_prediction(client):
    r=client.post('/v1/predict',json=SAMPLE,headers=H); assert r.status_code==200,r.text
    d=r.json(); assert 0<=d['risk']<=1 and len(d['explanations'])==3 and d['model_version']=='test-fixture'

@pytest.mark.parametrize('bad',[{'tenure':-1},{'MonthlyCharges':'not a number'},{'Contract':'invalid'},{'unexpected':123}])
def test_validation(client,bad): assert client.post('/v1/predict',json={**SAMPLE,**bad},headers=H).status_code==422

def test_batch(client):
    r=client.post('/v1/batch',json={'customers':[{'customerID':'a',**SAMPLE},{'customerID':'b',**SAMPLE}]},headers=H); assert r.status_code==200,r.text
    assert r.json()['summary']['total_customers']==2
    bad=client.post('/v1/batch',json={'customers':[{'customerID':'a',**SAMPLE}]*2},headers=H); assert bad.status_code==422

def test_batch_scores_include_every_client(client):
    customers = [{'customerID': '001', **SAMPLE}, {'customerID': '002', **SAMPLE, 'tenure': 36}]
    payload = {'customers': customers}
    assert client.post('/v1/score-batch', json=payload).status_code == 401
    assert client.post('/v1/score-batch', json={'customers': [customers[0]] * 2}, headers=H).status_code == 422
    response = client.post('/v1/score-batch', json=payload, headers=H)
    assert response.status_code == 200
    result = response.json()
    assert result['model_version'] == 'test-fixture'
    assert [row['customerID'] for row in result['customers']] == ['001', '002']
    prediction = client.post('/v1/predict', json=SAMPLE, headers=H).json()
    assert result['customers'][0]['risk'] == pytest.approx(prediction['risk'])

def test_budget(pipeline):
    _,parts,bundle,*_=pipeline; settings={**config()['campaign'],'budget_mad':100,'assumed_retention_effect':1.0}; targets,s=campaign(bundle,parts[2],settings)
    assert len(targets)<=2 and s['total_offer_cost_mad']<=100 and (targets.expected_net_gain_mad>0).all()

def test_drift(pipeline):
    _,parts,bundle,*_=pipeline; original=parts[0]; limits=config()['monitoring']; assert not drift_report(bundle,original,limits)['alert']
    altered=original.copy(); altered['MonthlyCharges']=1000; assert drift_report(bundle,altered,limits)['alert']

def test_monitor_missing(client): assert client.get('/v1/monitoring',headers=H).status_code==404

def test_model_info(client): assert client.get('/v1/model-info',headers=H).json()['threshold']>0


def test_configurable_campaign(client):
    customers = [{'customerID': key, **SAMPLE} for key in ('a', 'b', 'c', 'd')]
    settings = {'budget_mad': 0.3, 'offer_cost_mad': 0.1, 'margin_per_month_mad': 1000,
                'months': 6, 'assumed_retention_effect': 1}
    payload = {'customers': customers, 'settings': settings}
    assert client.post('/v1/campaigns', json=payload).status_code == 401
    response = client.post('/v1/campaigns', json=payload, headers=H)
    assert response.status_code == 200, response.text
    result = response.json()
    assert len(result['customers']) == 4
    assert result['summary']['targeted'] == 3
    assert result['summary']['total_offer_cost_mad'] == 0.3
    for change in ({'budget_mad': 0}, {'budget_mad': 0.09}, {'assumed_retention_effect': 0}):
        response = client.post('/v1/campaigns', json={**payload, 'settings': settings | change}, headers=H)
        assert response.status_code == 200
        assert response.json()['targeting'] == []
    response = client.post('/v1/campaigns', json={**payload, 'settings': settings | {'offer_cost_mad': 0}}, headers=H)
    assert response.status_code == 422


def test_monthly_csv_without_target(tmp_path, pipeline, monkeypatch):
    from scripts.monthly import process_month

    monkeypatch.setattr('scripts.monthly.joblib.load', lambda _: pipeline[2])
    source = tmp_path / 'unlabelled.csv'
    pd.DataFrame([{'customerID': '0007', **SAMPLE}]).to_csv(source, index=False)
    output = tmp_path / 'run'
    summary, drift = process_month(source, '2026-12', output, {'budget_mad': 0}, demo=True)
    assert summary['targeted'] == 0
    assert summary['demo'] and drift['small_sample_warning']
    assert pd.read_csv(output / 'scores.csv', dtype={'customerID': str}).customerID.tolist() == ['0007']
    with pytest.raises(FileExistsError):
        process_month(source, '2026-12', output, {}, demo=True)
    source.write_text('customerID,tenure\n0007,12\n')
    with pytest.raises(ValueError, match='Colonnes manquantes'):
        process_month(source, '2026-12', tmp_path / 'invalid', {}, demo=True)
    assert not (tmp_path / 'invalid').exists()


def test_api_request_id_redaction_and_rate_limit(pipeline):
    root, *_ = pipeline
    with TestClient(create_app(root / 'active.joblib', 'test-secret', rate_limit=3)) as session:
        invalid = session.post('/v1/predict', json={**SAMPLE, 'Contract': 'valeur confidentielle'}, headers=H)
        assert invalid.status_code == 422
        assert 'valeur confidentielle' not in invalid.text
        result = session.post('/v1/predict', json=SAMPLE, headers=H)
        assert result.status_code == 200
        assert result.headers['X-Request-ID'] == result.json()['request_id']
        assert session.get('/v1/model-info', headers=H).status_code == 200
        limited = session.get('/v1/model-info', headers=H)
        assert limited.status_code == 429 and int(limited.headers['Retry-After']) > 0
        assert session.get('/health').status_code == 200


@pytest.mark.parametrize('content', ['', 'customerID,tenure\n', 'customerID,tenure\nabc,3\n'])
def test_monthly_rejects_invalid_csv(tmp_path, content):
    from scripts.monthly import read_monthly_input

    source = tmp_path / 'invalid.csv'
    source.write_text(content)
    with pytest.raises(ValueError):
        read_monthly_input(source)


def test_monthly_csv_size_limit(tmp_path):
    from scripts.monthly import read_monthly_input

    source = tmp_path / 'oversized.csv'
    with source.open('wb') as stream:
        stream.truncate(8 * 1024 * 1024 + 1)
    with pytest.raises(ValueError, match='8 Mio'):
        read_monthly_input(source)
