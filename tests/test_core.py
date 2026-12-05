from supplyiq.core import sample,validate,load,orders,kpis,delay_model,forecast,inventory,stats,anomalies

def test_pipeline(tmp_path,monkeypatch):
    target = f'sqlite:///{tmp_path}/test.db'
    monkeypatch.setenv('DATABASE_URL', target)
    assert all(load(demo=True, target=target).values())
    assert all(load(demo=True, target=target).values())
    o=orders(); assert len(o)==5000; assert kpis(o)['gmv']>0
    scores,p=delay_model(o); assert 0<=scores['PR-AUC (average precision)']<=1; assert len(p)==1000
    f,m=forecast(o); assert len(f)==30 and m['MAE']>=0
    assert stats(o)['p_value']>=0; assert 'z' in anomalies(o)

def test_validation():
    o,i,p=sample(100); assert all(validate(o,i,p).values()); i.loc[0,'price']=-1; assert not validate(o,i,p)['nonnegative_values']

def test_inventory():
    assert inventory(100,20,7,.95,600)=={'safety_stock':88,'reorder_point':788,'reorder':True,'coverage_days':6.0}
