using System;
using System.Windows;
using System.Windows.Input;
using System.Windows.Interop;
using System.Windows.Media.Media3D;
using System.Windows.Media;
using System.Runtime.InteropServices;

// Only follows mouse events captured by this pet. No system-wide mouse hooks.
public sealed class FrogDrag {
    [StructLayout(LayoutKind.Sequential)]
    struct RectPx { public int left,top,right,bottom; }
    [DllImport("user32.dll")]
    static extern bool GetWindowRect(IntPtr hwnd, out RectPx bounds);
    [DllImport("user32.dll")]
    static extern bool SetWindowPos(IntPtr hwnd, IntPtr after, int x,int y,int w,int h,uint flags);
    const uint KeepSizeOrderFocus = 0x0001 | 0x0004 | 0x0010;
    readonly UIElement target;
    readonly double[] rows;
    IntPtr hwnd;
    int offsetX,offsetY,lastX,lastY;
    long lastInput;
    // Keep recent pointer samples in physical pixels without allocating on move.
    struct Sample { public double time; public int x,y; }
    readonly Sample[] trail=new Sample[32];
    int count;
    static double Now { get { return System.Diagnostics.Stopwatch.GetTimestamp()*1000.0/System.Diagnostics.Stopwatch.Frequency; } }
    public void Record(int x,int y,double ms) {
        if(count>0 && ms-trail[(count-1)%trail.Length].time<2) return;
        trail[count++%trail.Length]=new Sample { time=ms,x=x,y=y };
    }
    public Vector Velocity(double now) {
        if(count<2) return new Vector();
        var end=trail[(count-1)%trail.Length];
        double age=now-end.time;
        if(age>=55) return new Vector();
        double vx=0,vy=0,total=0;
        for(int i=count-2;i>=Math.Max(0,count-trail.Length);i--){
            var s=trail[i%trail.Length];
            double dt=end.time-s.time;
            if(dt>80) break;
            if(dt<12) continue;
            double weight=1/(dt*dt);
            double dx=(end.x-s.x)/dt,dy=(end.y-s.y)/dt;
            if(dx*vx+dy*vy<0) break;
            vx+=weight*dx; vy+=weight*dy; total+=weight;
        }
        if(total==0) return new Vector();
        return new Vector(vx,vy)*(Math.Min(1,(55-age)/40)/total);
    }
    IntPtr glide;
    int startX,startY,minX,minY,maxX,maxY;
    double duration,started;
    Vector travel;
    MeshGeometry3D mesh;
    Point3DCollection carry;
    Vector force;
    double impact, impactX, impactY, seatAmount, wallX, wallY;
    TimeSpan lastFrame;
    public bool Active { get { return glide!=IntPtr.Zero; } }
    public void Animate(MeshGeometry3D rig,double seat) {
        mesh=rig;
        carry=rig.Positions;
        seatAmount=seat;
        impact=-1;
        wallX=wallY=-1;
        lastFrame=TimeSpan.MinValue;
        CompositionTarget.Rendering+=Render;
    }
    void Render(object sender,EventArgs args) {
        var stamp=((RenderingEventArgs)args).RenderingTime;
        if(stamp==lastFrame) return;
        lastFrame=stamp;
        if(!Advance()) CancelGlide();
    }
    static double Smooth(double t) {
        t=Math.Min(1,Math.Max(0,t));
        return t*t*(3-2*t);
    }
    // Keep the exact pose at release. The torso catches up first, then the
    // hands and heels settle as the frog brakes. All distances use artwork units.
    void PoseInFlight(double ms,double t) {
        double fade=1-Smooth(ms/158);
        double catchUp=Smooth(ms/85);
        double land=impact<0 ? 0 : ms-impact;
        double settle=impact<0 ? 1 : 1-Smooth(land/240);
        double recoil=impact<0 ? 0 : Math.Sin(land*.029)*Math.Exp(-land/110)*settle;
        double weight=catchUp*settle;
        double xFollow=wallX<0 ? 1 : 1-Smooth((ms-wallX)/135);
        double yFollow=wallY<0 ? 1 : 1-Smooth((ms-wallY)/135);
        double lean=weight*(1-.67*t)*force.X*xFollow+recoil*impactX;
        double spring=weight*(1-.7*t)*force.Y*yFollow+recoil*impactY;
        double rise=(1-fade)*(1-Smooth(t))*34;
        double stride=weight*(1-.8*t);
        double squash=1-.10*recoil-.025*spring;
        var points=new Point3DCollection(carry.Count);
        int i=0;
        foreach(double y in rows) {
            double head=1-Smooth((y-190)/330);
            double hand=Math.Max(0,1-Math.Abs(y-525-38*seatAmount)/140);
            double leg=Smooth((y-565+seatAmount*35)/150);
            for(int col=-2;col<=2;col++,i++) {
                double x=col*189.5;
                double arm=Math.Abs(col)==2 ? hand : 0;
                double side=Math.Sign(col);
                double dx=lean*(47*head-23*leg-35*arm)+side*(17*arm+12*leg)*stride;
                double dy=rise-x*.16*lean*head+arm*(58*stride+35*spring-side*48*lean)
                    +leg*(25*stride+side*34*lean)+ (715-y)*(squash-1);
                double px=379+x+dx+x*.033*recoil;
                double py=760-y+dy;
                points.Add(new Point3D(px+fade*(carry[i].X-379-x),
                    py+fade*(carry[i].Y-760+y),0));
            }
        }
        points.Freeze();
        mesh.Positions=points;
    }
    public bool Release(double scale) {
        var v=Velocity(Now);
        RectPx r;
        if(hwnd==IntPtr.Zero || !GetWindowRect(hwnd,out r)) return false;
        var area=System.Windows.Forms.Screen.FromHandle(hwnd).WorkingArea;
        minX=area.Left; minY=area.Top;
        maxX=Math.Max(minX,area.Right-(r.right-r.left));
        maxY=Math.Max(minY,area.Bottom-(r.bottom-r.top));
        startX=Math.Max(minX,Math.Min(maxX,r.left));
        startY=Math.Max(minY,Math.Min(maxY,r.top));
        if(startX!=r.left || startY!=r.top)
            SetWindowPos(hwnd,IntPtr.Zero,startX,startY,0,0,KeepSizeOrderFocus);
        // DIPs/ms. Subtract the precision-placement dead zone before capping speed.
        double speed=Math.Min(1.25,(v.Length*scale-.28)*.75);
        if(speed<=0) return false;
        duration=Math.Min(320,120+160*speed);
        travel=v*(speed*duration/(2*scale*v.Length));
        if(travel.Length*scale<3) return false;
        force=v*(speed/(1.25*v.Length));
        lastX=startX; lastY=startY;
        started=Now;
        glide=hwnd;
        return true;
    }
    bool Advance() {
        if(glide==IntPtr.Zero) return false;
        // Integrate constant deceleration from elapsed time, not timer tick count.
        double ms=Now-started;
        double t=Math.Min(1,ms/duration);
        double fraction=t*(2-t);
        int x=Math.Max(minX,Math.Min(maxX,startX+(int)Math.Round(travel.X*fraction)));
        int y=Math.Max(minY,Math.Min(maxY,startY+(int)Math.Round(travel.Y*fraction)));
        if(x!=lastX || y!=lastY){
            if(!SetWindowPos(glide,IntPtr.Zero,x,y,0,0,KeepSizeOrderFocus)) return false;
            lastX=x; lastY=y;
        }
        bool stopX=travel.X==0 || (travel.X<0 ? x==minX : x==maxX);
        bool stopY=travel.Y==0 || (travel.Y<0 ? y==minY : y==maxY);
        if(stopX && !stopY && wallX<0) wallX=ms;
        if(stopY && !stopX && wallY<0) wallY=ms;
        if(impact<0 && (t>=1 || (stopX && stopY))){
            impact=ms;
            impactX=wallX<0 ? force.X*(.62+1-t) : 0;
            impactY=Math.Abs(force.Y)*.42;
        }
        // Fade the airborne pose into contact even on an early edge hit.
        if(impact>=0) t+=(1-t)*Smooth((ms-impact)/85);
        PoseInFlight(ms,t);
        return impact<0 || ms-impact<240;
    }
    public void CancelGlide(){
        CompositionTarget.Rendering-=Render;
        glide=IntPtr.Zero;
        mesh=null;
        carry=null;
    }
    public FrogDrag(UIElement target, double[] rows) {
        this.target=target;
        this.rows=rows;
    }
    public void Begin(Window window,int pressX,int pressY,double heldMs) {
        End();
        CancelGlide();
        count=0;
        if(heldMs<80) Record(pressX,pressY,Now-heldMs);
        RectPx bounds;
        var handle=new WindowInteropHelper(window).Handle;
        if(handle==IntPtr.Zero || !GetWindowRect(handle,out bounds)) return;
        hwnd=handle;
        lastX=bounds.left; lastY=bounds.top;
        lastInput=0;
        offsetX=lastX-pressX; offsetY=lastY-pressY;
        target.MouseMove+=OnMove;
    }
    void OnMove(object sender,MouseEventArgs e) {
        if(!target.IsMouseCaptured || e.LeftButton!=MouseButtonState.Pressed) return;
        // Coalesce bursts from high-polling mice. The timer and button-up
        // paths always take the latest position, even inside this interval.
        long now=System.Diagnostics.Stopwatch.GetTimestamp();
        if(now-lastInput<System.Diagnostics.Stopwatch.Frequency/200) return;
        lastInput=now;
        var point=System.Windows.Forms.Cursor.Position;
        Move(point.X,point.Y);
    }
    public bool Move(int screenX,int screenY) {
        if(hwnd==IntPtr.Zero) return false;
        int x=screenX+offsetX,y=screenY+offsetY;
        if(x==lastX && y==lastY) return true;
        Record(screenX,screenY,Now);
        if(!SetWindowPos(hwnd,IntPtr.Zero,x,y,0,0,KeepSizeOrderFocus)) return false;
        lastX=x; lastY=y;
        return true;
    }
    public void End() {
        if(hwnd!=IntPtr.Zero) target.MouseMove-=OnMove;
        hwnd=IntPtr.Zero;
    }
    public Point3DCollection Pose(double seconds,double sway,double seat,double grip) {
        var v=new Point3DCollection(rows.Length*5);
        double strength=Math.Min(1,seconds/.18);
        double kick=strength*Math.Sin(14*seconds)*(.73+.27*Math.Cos(3*seconds));
        double swing=strength*(.033*Math.Sin(6*seconds)+sway);
        double wave=strength*Math.Sin(11*seconds);
        double lift=strength*(30+3*Math.Sin(6*seconds));
        double hip=570-36*seat;
        foreach(double y in rows) {
            double arm=Math.Max(0,1-Math.Abs(y-525-38*seat)/139);
            double t=Math.Max(0,Math.Min(1,(713-y)/(713-hip)));
            double leg=1-t*t*(3-2*t);
            double lag=15*Math.Tanh(swing*(y-grip)/15);
            for(int col=-2;col<=2;col++) {
                int sign=Math.Sign(col);
                double x=189.5*col,hand=Math.Abs(col)==2?arm:0;
                double dx=sign*(32+19*sign*wave)*hand*strength+leg*(sign*10*strength+18*kick);
                double dy=hand*(35-38*sign*wave)*strength+leg*(sign*34*kick+6*strength);
                v.Add(new Point3D(379+x+lag+dx,760-y+lift+dy+x*swing,0));
            }
        }
        v.Freeze();
        return v;
    }
}
