package cn.soulband.app

// Hit areas use the 1254px illustration. Approach points use the PC's 600-unit floor.
internal class Spot(
    val name: String, val x: Int, val y: Int, val walkX: Int, val walkY: Int,
    private vararg val bounds: Int
) {
    fun contains(px: Float, py: Float): Boolean {
        for (i in bounds.indices step 4) {
            if (px >= bounds[i] && px <= bounds[i + 2] && py >= bounds[i + 1] && py <= bounds[i + 3]) return true
        }
        return false
    }
}

internal class RoomActions(
    val bed: Spot, val craft: Spot, val stage: Spot, val window: Spot,
    val bedX: Int, val bedY: Int, val bedScale: Float, val settle: Int, val wake: Int,
    val craftMs: Int, val stageMs: Int, val windowMs: Int,
    val signature: Spot = stage
) {
    val spots = listOf(bed, craft, stage, window)
}

private val cheese = Spot("啃奶酪", 690, 540, 368, 396, 598,472,780,738)

internal val roomActions = mapOf(
    "milk_frog" to RoomActions(
        Spot("荷叶小床", 395, 224, 345, 392, 108,135,645,368, 635,350,745,815),
        Spot("电脑", 284, 450, 195, 392, 165,365,388,555),
        Spot("投篮", 98, 757, 106, 392, 25,688,170,830),
        Spot("阳台吹风", 1035, 369, 438, 392, 882,100,1180,706),
        239,290,.42f,1250,1250,6000,23000,6800),
    "milk_egg" to RoomActions(
        Spot("蛋壳窝", 245, 560, 215, 420, 52,308,490,770),
        Spot("迷你烤箱", 633, 516, 295, 405, 500,442,746,596),
        Spot("不倒翁摇晃", 104, 751, 132, 418, 36,672,172,830),
        Spot("星光风铃窗", 1045, 295, 438, 402, 820,85,1210,730),
        265,668,.68f,1150,1150,2250,2400,3500),
    "milk_dog" to RoomActions(
        Spot("原木狗窝", 270, 590, 190, 405, 43,355,466,785),
        Spot("狗粮碗", 550, 700, 275, 392, 476,650,624,756, 584,582,786,722),
        Spot("网球篮", 120, 760, 145, 412, 28,690,214,836),
        Spot("小院草坪门", 1020, 420, 442, 385, 875,90,1195,740),
        302,738,.60f,1150,730,2520,2200,4200),
    "milk_capy" to RoomActions(
        Spot("大贝壳床", 288, 590, 195, 410, 98,365,528,775),
        Spot("水母泡泡机", 596, 540, 368, 396, 528,495,803,735),
        Spot("冲浪拍肚皮", 116, 747, 145, 415, 20,560,102,792, 84,725,186,823),
        Spot("珊瑚礁观景窗", 1010, 406, 442, 392, 835,75,1254,735),
        325,695,.62f,1050,850,4200,2400,5100),
    "milk_mouse" to RoomActions(
        Spot("复古小床", 285, 540, 195, 395, 48,388,572,755),
        cheese,
        Spot("黄铜跑轮", 195, 850, 174, 465, 78,725,310,1007),
        Spot("拱门", 1000, 480, 455, 392, 815,296,1195,760),
        302,646,.58f,850,780,2400,3600,1900, signature = cheese),
    "soy_milk" to RoomActions(
        Spot("真皮沙发", 245, 609, 175, 405, 16,520,468,780),
        Spot("留声机", 625, 455, 385, 396, 492,390,828,752),
        Spot("聚光灯舞台", 145, 930, 60, 440, 0,815,298,1065, 146,665,242,908),
        Spot("高层夜景窗", 1040, 361, 448, 395, 895,108,1205,735),
        265,705,.62f,780,700,4800,2500,5200)
)
