"""Member-owned public demand editing; existing covenant versions stay immutable."""
from fastapi import APIRouter,Header,HTTPException,Request
from pydantic import BaseModel,Field
import storage as db
from members import require_member
from business import item

router=APIRouter(prefix='/api/demands')
class Edit(BaseModel):
    text:str=Field(min_length=2,max_length=1500)
class Delete(BaseModel):
    ids:list[str]=Field(min_length=1,max_length=100)
def allowed(demand,actor,local):return local or demand['member_id']==actor

def feedback_options(raw,actor):
    import engine,sensing,quiet_rules
    state=sensing.prepare(raw)
    active=engine.active_proposal(state)
    if not active:return []
    targets=set()
    for clause in active['clauses']:
        if clause['kind']!='quiet':continue
        inside,cycle=engine.quiet_window(state,clause)
        if not inside:continue
        scope=quiet_rules.scope(clause,[m['id'] for m in state['members']])['member_ids']
        targets.update(r['target'] for r in raw['reminders'] if r.get('kind') in ('auto','followup') and r.get('cycle')==cycle and r['target'] in scope and r['target']!=actor)
    return [{'id':m['id'],'name':m['name']} for m in state['members'] if m['id'] in targets]

@router.put('/{identity}')
def edit(identity:str,body:Edit,request:Request,x_member_id:str=Header(default='m1')):
    def save(state):
        require_member(state,x_member_id)
        demand=item(state,'demands',identity)
        if not allowed(demand,x_member_id,request.state.local_demo):raise HTTPException(403,'只能修改本人诉求')
        if len(body.text.strip())<2:raise HTTPException(400,'请输入具体诉求')
        demand['text']=body.text.strip()
        db.trace(state,'修改公开诉求','已有公约版本保留，重新生成并审核后才改变约定')
        return demand
    return db.mutate(save)

@router.post('/delete')
def delete(body:Delete,request:Request,x_member_id:str=Header(default='m1')):
    def save(state):
        require_member(state,x_member_id)
        if len(set(body.ids))!=len(body.ids):raise HTTPException(400,'诉求不能重复选择')
        demands=[item(state,'demands',identity) for identity in body.ids]
        if any(not allowed(d,x_member_id,request.state.local_demo) for d in demands):raise HTTPException(403,'所选诉求包含无权删除的记录')
        state['demands']=[d for d in state['demands'] if d['id'] not in set(body.ids)]
        db.trace(state,'删除公开诉求',f'删除 {len(demands)} 条，已有公约版本保留')
        return {'deleted':body.ids}
    return db.mutate(save)
