"""Check both desktop profiles across independent Python processes."""
import os
from pathlib import Path
import subprocess
import sys
import uuid

root = Path(__file__).resolve().parents[1]
if len(sys.argv)==1:
    folder = root / "tests/.data" / ("editions-"+uuid.uuid4().hex)
    for edition, phase in (("user","first"), ("developer","first"), ("user","restart")):
        home = folder / edition
        home.mkdir(parents=True,exist_ok=True)
        env = dict(os.environ, SOULBAND_EDITION=edition, SOULBAND_MILK_UI="1",
                   SOULBAND_INITIAL_MODE="demo" if edition=="developer" else "unconfigured",
                   SOULBAND_DB=str(home/"room.sqlite3"), SOULBAND_CACHE_CONFIG=str(home/"cache.json"))
        subprocess.run([sys.executable, "-X", "utf8", __file__, phase], cwd=root, env=env, check=True)
    env["SOULBAND_DB"]=str(folder/"user"/"upgrade.sqlite3")
    subprocess.run([sys.executable,"-X","utf8",__file__,"upgrade"],cwd=root,env=env,check=True)
    print("edition isolation OK")
else:
    sys.path.insert(0,str(root))
    import configure_test
    if sys.argv[1]=="upgrade":
        import storage as db
        def legacy(state):
            state["members"][0].update(name="旧用户",avatar="big")
        db.mutate(legacy)
    configure_test.main()
    from fastapi.testclient import TestClient
    import app, connection_api
    user = os.environ["SOULBAND_EDITION"]=="user"
    assert connection_api.PORT == (28766 if user else 38766)
    assert connection_api.TLS_DIR.parent == Path(os.environ["SOULBAND_DB"]).parent
    c = TestClient(app.app, client=("127.0.0.1", 51234))
    c.headers["X-Member-Id"]="m2"
    state=c.get("/api/state").raise_for_status().json()
    if sys.argv[1]=="upgrade":
        assert state["identity"]["profile_ready"] and state["identity"]["starter"]==[]
        assert state["members"][0]["name"]=="旧用户" and state["members"][0]["avatar"]=="big"
        with db.connection() as conn:
            original=conn.execute("SELECT account_id FROM local_account").fetchone()[0]
        configure_test.main()
        with db.connection() as conn:
            assert conn.execute("SELECT account_id FROM local_account").fetchone()[0]==original
        assert original not in c.get("/api/state").text
    elif sys.argv[1]=="restart":
        assert state["members"][0]["name"]=="用户版隔离验证"
        assert state["members"][0]["avatar"]=="little"
        assert [r["text"] for r in c.get("/api/frog-memory").json()["items"]]==["本机私有"]
        assert len(state["members"])==2 and state["identity"]["profile_ready"]
    elif user:
        assert state["room_setup_pending"] and state["mode"]=="unconfigured"
        assert state["identity"]["guided"] and not state["identity"]["profile_ready"]
        c.put("/api/local-account",json={"name":"本机测试","avatar":"big"}).raise_for_status()
        assert c.get("/api/state").json()["identity"]["profile_ready"]
        c.put("/api/room/setup",json={"member_count":3}).raise_for_status()
        assert c.get("/api/state").json()["identity"]["member_id"]=="m1"
        for path in ("clock","devices/m2/pc"):
            assert c.put("/api/"+path,json={}).status_code==403
        assert c.post("/api/demo/seat",json={"member_id":"m2"}).status_code==403
        assert c.put("/api/settings",json={"mode":"demo","model":"demo"}).status_code==403
        c.put("/api/profile",json={"name":"用户版隔离验证","avatar":"little"}).raise_for_status()
        for kind,text in [("personal","本机私有"),("room","旧寝室共有")]:
            c.post("/api/frog-memory",json={"kind":kind,"text":text}).raise_for_status()
        code=c.post("/api/access/code",json={"member_id":"m1"}).json()["code"]
        token=c.post("/api/access/redeem",json={"code":code}).json()["token"]
        peer={"Authorization":"Bearer "+token}
        assert c.put("/api/profile",headers=peer,json={"name":"远端改名"}).status_code==403
        assert "本机私有" not in c.get("/api/frog-memory",headers=peer).text
        assert c.get("/api/frog-memory",headers={**peer,"X-Local-Personal":"1"}).status_code==403
        old_invite=c.post("/api/connection/pair-code",json={"member_id":"m2","device":"pc"}).raise_for_status().json()
        c.post("/api/connection/new-room",json={"current_room_id":c.get("/api/state").json()["room_id"],"member_count":2}).raise_for_status()
        assert c.post("/api/access/redeem",json={"code":old_invite["code"],"platform":"pc"}).status_code==401
    else:
        assert state["identity"]["member_id"]=="m2" and state["mode"]=="demo"
        assert state["members"][0]["name"]!="用户版隔离验证"
        c.put("/api/profile",json={"name":"开发者"}).raise_for_status()
