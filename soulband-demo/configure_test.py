"""Prepare the persistent acceptance sandbox without resetting existing records."""
import os
import storage as db


def main():
    def new_room():
        state = db.seed(sample_room=os.getenv("SOULBAND_EDITION")=="developer")
        if os.getenv("SOULBAND_MILK_UI") == "1":
            state["clock"]["mode"] = "real"
        if os.getenv("SOULBAND_EDITION")=="user" or os.getenv("SOULBAND_FIRST_RUN")=="1":
            state["guided_start"]=True
        return state

    def configure(state, conn):
        if state.get("room_setup_pending") and os.getenv("SOULBAND_EDITION")=="user":
            state["guided_start"]=True
        # Older launchers forced Ollama on every boot. Ask once before using it.
        if not state.get("model_configured"):
            state.update(mode="unconfigured", model="", analysis=None)
        state["simulate_devices"] = os.getenv("SOULBAND_EDITION")=="developer"
        state["environment"] = "独立验收测试库 · 保留重启前记录"
        if os.getenv("SOULBAND_EDITION")=="user":
            if not state.get("room_setup_pending") and not state.get("profile_ready"):
                db.ensure_local_account(state, conn)
            state["environment"]="宿伴 Soulband"
            state["clock"]["mode"]="real"
        if os.getenv("SOULBAND_MILK_UI") != "1":
            db.trace(state, "宿主环境已准备", "模型由用户选择；本库重启不清空")
    db.transact(configure, initial_state=new_room)
    if os.getenv("SOULBAND_MILK_UI") != "1":
        print("Acceptance database:", db.DB_PATH)


if __name__ == "__main__": main()
