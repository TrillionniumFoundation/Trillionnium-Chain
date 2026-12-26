"""Set terms on a new contract before funding. Test retained and prospective service."""
from pathlib import Path
import sys

HERE=Path(__file__).resolve().parent
PRIOR=HERE.parent/"cell_repair_confirmations"
sys.path.insert(0,str(PRIOR))
from programs import BASE, driver, require, sha
from build import probe


def terms(policy,latest,width):
    require(policy in ("all","bounded") and latest in (4,5) and 1<=width<=3,"budget")
    # Both plans cover every subset of the three possibly missing members.
    # The global plan assumes the latest start and the narrowest lane.
    if policy=="all":
        latest,width=5,1
    deadline=latest+(3+width-1)//width+6
    end=deadline+2
    require(end<=16,"member lease")
    return deadline,end


def replace(data,left,right,count=1):
    require(data.count(left)==count,"unexpected template for "+left)
    return data.replace(left,right)


def with_terms(raw):
    data=raw.decode()
    data=replace(data,"retain_until_height: 12,",'retain_until_height: terms().1,',2)
    data=replace(data,"repair_deadline_height: 11,",'repair_deadline_height: terms().0,',2)
    return (data+"""
fn terms() -> (u64,u64) {
    let d = std::env::var("TEST_REPAIR_DEADLINE").unwrap().parse::<u64>().unwrap();
    let e = std::env::var("TEST_VERSION_END").unwrap().parse::<u64>().unwrap();
    assert!((11..=14).contains(&d) && e == d+2 && e <= 16);
    (d,e)
}
""").encode()


def programs():
    base=with_terms(probe())
    raw=with_terms(driver()).decode()
    raw=replace(raw,'json!({"result":v,"service":service,"ledger":state(node,budgets,owner)})',
        """let horizon:Vec<_>=(1..=6).map(|s|owner.service_set(h,h+s,deadline()).is_ok()).collect();
    json!({"result":v,"service":service,"horizon":horizon,"ledger":state(node,budgets,owner)})""")
    raw=replace(raw,'for index in 0..=6 {','''let delay=std::env::var("TEST_LATE_START").unwrap().parse::<u64>().unwrap();
    assert!(delay<=1);
    for index in 0..=6 {''')
    # The start height already passed to the sponsor includes any delay.
    # The immutable terms remain exactly as first declared.
    raw=replace(raw,'assert!(delay<=1);','assert!(delay<=1 && (4..=5).contains(&(start-delay)));')
    return {"control":base,"instrumented":base,"confirmation":raw.encode()}
