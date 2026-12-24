package cn.soulband.app

internal data class Spot(val name: String, val line: String, val x: Float, val y: Float)
internal data class RoomActions(val bed: Spot, val craft: Spot, val stage: Spot, val window: Spot)

internal val roomActions = mapOf(
    "milk_frog" to RoomActions(
        Spot("荷叶小床", "裹好荷叶被，听雨睡一会儿。", .32f, .19f),
        Spot("荷叶小桌", "荷叶茶泡好啦，给你留一杯！", .20f, .43f),
        Spot("投篮", "三分球，呱！进啦！", .80f, .78f),
        Spot("阳台吹风", "风里有荷花的香味呢。", .83f, .32f)),
    "milk_egg" to RoomActions(
        Spot("蛋壳窝", "缩回蛋壳，暖乎乎的……", .19f, .46f),
        Spot("迷你烤箱", "叮！小蛋糕出炉啦！", .48f, .40f),
        Spot("不倒翁摇晃", "左摇右晃，就是倒不了！", .80f, .78f),
        Spot("星光风铃窗", "听，星星在敲风铃！", .83f, .25f)),
    "milk_dog" to RoomActions(
        Spot("原木狗窝", "抱紧骨头，做个好梦。", .20f, .49f),
        Spot("狗粮碗", "开饭啦！尾巴停不下来！", .43f, .55f),
        Spot("网球篮", "扔高一点，我接得住！", .80f, .78f),
        Spot("小院草坪门", "汪！草地上有个小脚印。", .82f, .36f)),
    "milk_capy" to RoomActions(
        Spot("大贝壳床", "躺进贝壳，听海浪数数。", .22f, .49f),
        Spot("水母泡泡机", "咕噜，送你一串泡泡。", .48f, .43f),
        Spot("冲浪拍肚皮", "浪来啦，肚皮打个拍子！", .80f, .78f),
        Spot("珊瑚礁观景窗", "小鱼也来打招呼了。", .81f, .34f)),
    "milk_mouse" to RoomActions(
        Spot("复古小床", "小格子被里藏着奶酪梦。", .22f, .44f),
        Spot("奶酪线轴桌", "切一块最大的奶酪给你！", .54f, .41f),
        Spot("黄铜跑轮", "吱！看我的无敌风火轮！", .80f, .78f),
        Spot("杰瑞墙洞门", "嘘，门外有小脚步声！", .80f, .39f)),
    "soy_milk" to RoomActions(
        Spot("真皮沙发", "本小姐要睡美容觉了。", .20f, .49f),
        Spot("留声机", "这首老唱片，陪我听完吧。", .49f, .37f),
        Spot("聚光灯舞台", "本小姐就是豆奶啦！", .80f, .78f),
        Spot("高层夜景窗", "今晚的星光，分你一半。", .83f, .32f))
)
