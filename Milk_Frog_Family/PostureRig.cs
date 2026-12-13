// Artwork coordinates for a half-body. Each pair of rows constrains height,
// an interior landmark (eye, hand or inner heel) and the outside silhouette.
// The last rows keep both heels on the same ground plane as the hips descend.
public sealed class PostureRig {
    static readonly double[,] joints = {
        {0,0,90,84,155,150}, {74,135,95,84,155,150},
        {200,249,95,84,156,146}, {279,313,105,98,167,155},
        {340,380,122,115,182,162}, {400,445,169,158,220,205},
        {480,535,202,186,248,247}, {531,576,202,192,224,215},
        {575,590,148,154,188,213}, {612,609,104,135,170,220},
        {654,650,41,84,169,224}, {657,687,41,87,169,217},
        {697,706,44,107,168,195}, {715,715,57,124,158,183},
        {760,760,57,124,158,183}
    };
    const int W=379,H=380;
    readonly byte[] stand, sit;
    public PostureRig(byte[] a,byte[] b){stand=a; sit=b;}
    static double Joint(int n,int k,double p){
        return joints[n,k]+(joints[n,k+1]-joints[n,k])*p;
    }
    static double Map(double x,double a,double b,double u,double v){
        if(x<=a) return x*u/a;
        if(x>=b) return v+x-b;
        return u+(v-u)*(x-a)/(b-a);
    }
    // Bilinear sampling in premultiplied colour keeps the cutout clean.
    static void Sample(byte[] src,double x,double y,double[] c){
        x=System.Math.Max(0,System.Math.Min(W-1.001,x));
        y=System.Math.Max(0,System.Math.Min(H-1.001,y));
        int i=4*((int)y*W+(int)x);
        double fx=x-(int)x,fy=y-(int)y;
        for(int j=0;j<4;j++,i++){
            double top=src[i]+(src[i+4]-src[i])*fx;
            double bot=src[i+4*W]+(src[i+4*W+4]-src[i+4*W])*fx;
            c[j]=top+(bot-top)*fy;
        }
    }
    public byte[] Frame(double p){
        var data=new byte[4*W*H];
        double[] a=new double[4], b=new double[4], row=new double[6];
        int n=0;
        for(int y=35;y<360;y++){
            double h=y*2+1;
            while(h>Joint(n+1,0,p)) n++;
            double t=(h-Joint(n,0,p))/(Joint(n+1,0,p)-Joint(n,0,p));
            for(int k=0;k<6;k++) row[k]=joints[n,k]+(joints[n+1,k]-joints[n,k])*t;
            double inner=row[2]+(row[3]-row[2])*p, outer=row[4]+(row[5]-row[4])*p;
            for(int x=58;x<321;x++){
                double d=x*2+1-379, sign=d<0?-1:1;
                double dx=d*sign;
                double u=Map(dx,inner,outer,row[2],row[4]);
                double v=Map(dx,inner,outer,row[3],row[5]);
                Sample(stand,189+sign*u*.5,(row[0]-1)*.5,a);
                Sample(sit,189+sign*v*.5,(row[1]-1)*.5,b);
                int i=4*(y*W+x);
                for(int j=0;j<4;j++) data[i+j]=(byte)(.5+a[j]+p*(b[j]-a[j]));
            }
        }
        return data;
    }
}
