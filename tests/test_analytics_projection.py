import pandas as pd
import pytest
from pandera.errors import SchemaErrors
from src.tutor.analytics_projection import institutional_summary

def fixture():
    return pd.DataFrame([
        ("a","P1","D","S","C","synthetic",20.),
        ("b","P1","D","S","C","synthetic",80.),
        ("c","P2","D","S","C","synthetic",100.),
    ],columns=["learner_id","province","district","school","classroom","origin","mark"])

def test_rollups():
    data=fixture()
    result=institutional_summary(data)
    national=result[result.grouping_id==15].iloc[0]
    assert national.learners==3
    assert national.mean_mark==pytest.approx(200/3)
    assert national.sample_sd==pytest.approx(data.mark.std())
    classrooms=result[result.grouping_id==0]
    assert classrooms.learners.tolist()==[2,1]
    assert classrooms.mean_mark.tolist()==[50.,100.]
    assert len(result)==9

@pytest.mark.parametrize("column,value",[("origin","real_learner"),("mark",101.),("mark",float("nan")),("learner_id","b"),("school","")])
def test_invalid_evidence(column,value):
    data=fixture()
    data.loc[0,column]=value
    with pytest.raises(SchemaErrors):
        institutional_summary(data)
