"""Prepare the persistent acceptance sandbox without resetting existing records."""
import os
import storage as db


def main():
    def new_room():
        state = db.seed(sample_room=False)
        if os.getenv("SOULBAND_MILK_UI") == "1":
            state["clock"]["mode"] = "real"
        return state

    def configure(state):
        # Older launchers forced Ollama on every boot. Ask once before using it.
        if not state.get("model_configured"):
            state.update(mode="unconfigured", model="", analysis=None)
        state["simulate_devices"] = False
        state["environment"] = "独立验收测试库 · 保留重启前记录"
        if os.getenv("SOULBAND_MILK_UI") != "1":
            db.trace(state, "宿主环境已准备", "模型由用户选择；本库重启不清空")
    db.mutate(configure, initial_state=new_room)
    if os.getenv("SOULBAND_MILK_UI") != "1":
        print("Acceptance database:", db.DB_PATH)


if __name__ == "__main__": main()
