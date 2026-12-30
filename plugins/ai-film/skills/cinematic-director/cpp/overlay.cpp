// Draws the graphics of a shot with transparency (macOS Core Graphics) and answers value questions.
//   overlay composite|review WIDTH HEIGHT    raw RGBA frames on stdout, straight alpha
//   overlay dump 0,24,35                     values of every track at those frames, in that order
#include <CoreGraphics/CoreGraphics.h>
#include <CoreText/CoreText.h>
#include <cmath>
#include <cstdio>
#include <cstring>
#include <sstream>
#include "timeline.hpp"
#include "shot_data.hpp"
using namespace cine;

static void ink(CGContextRef c,unsigned k,double a){
    CGContextSetRGBStrokeColor(c,(k>>16&255)/255.,(k>>8&255)/255.,(k&255)/255.,a);
    CGContextSetRGBFillColor(c,(k>>16&255)/255.,(k>>8&255)/255.,(k&255)/255.,a);
}
// The context has y up and canvas pixels. Points arrive normalised with y down.
static CGPoint px(const Shot& s,XY p){return {p[0]*s.w,(1-p[1])*s.h};}
static void text(CGContextRef c,CGPoint p,const std::string& t,double size,unsigned k,double a,bool centred){
    CTFontRef font=CTFontCreateWithName(CFSTR("Helvetica-Bold"),size,nullptr);
    CGFloat rgba[]={(k>>16&255)/255.,(k>>8&255)/255.,(k&255)/255.,a};
    CGColorSpaceRef space=CGColorSpaceCreateDeviceRGB(); CGColorRef colour=CGColorCreate(space,rgba);
    const void* names[]={kCTFontAttributeName,kCTForegroundColorAttributeName}; const void* values[]={font,colour};
    CFDictionaryRef d=CFDictionaryCreate(nullptr,names,values,2,&kCFTypeDictionaryKeyCallBacks,&kCFTypeDictionaryValueCallBacks);
    CFStringRef str=CFStringCreateWithCString(nullptr,t.c_str(),kCFStringEncodingUTF8);
    CFAttributedStringRef as=CFAttributedStringCreate(nullptr,str,d); CTLineRef line=CTLineCreateWithAttributedString(as);
    double w=CTLineGetTypographicBounds(line,nullptr,nullptr,nullptr);
    CGContextSetTextPosition(c,centred?p.x-w/2:p.x,p.y); CTLineDraw(line,c);
    CFRelease(line);CFRelease(as);CFRelease(str);CFRelease(d);CGColorRelease(colour);CGColorSpaceRelease(space);CFRelease(font);
}
static void draw(CGContextRef c,const Shot& s,const Node& n,int f){
    double a=value<double>(s,n.id,"opacity",f,1.);
    if(!visible(s,n,f)||a<=0)return;
    ink(c,n.colour,a);
    if(n.type=="polyline"){
        double trim=std::clamp(value<double>(s,n.id,"trim_end",f,1.),0.,1.),total=0;
        std::vector<CGPoint> p; for(auto q:n.points)p.push_back(px(s,q));
        for(size_t i=1;i<p.size();i++)total+=std::hypot(p[i].x-p[i-1].x,p[i].y-p[i-1].y);
        double left=trim*total; if(left<=0)return;
        CGContextBeginPath(c); CGContextMoveToPoint(c,p[0].x,p[0].y);
        for(size_t i=1;i<p.size()&&left>0;i++){
            double l=std::hypot(p[i].x-p[i-1].x,p[i].y-p[i-1].y),u=l>0?std::min(1.,left/l):1;
            CGContextAddLineToPoint(c,p[i-1].x+(p[i].x-p[i-1].x)*u,p[i-1].y+(p[i].y-p[i-1].y)*u); left-=l;
        }
        CGContextSetLineWidth(c,n.width); CGContextSetLineCap(c,kCGLineCapRound); CGContextSetLineJoin(c,kCGLineJoinRound); CGContextStrokePath(c);
    }else if(n.type=="circle"){
        CGPoint p=px(s,place(s,n,f)); double r=n.radius*value<double>(s,n.id,"scale",f,1.);
        CGContextSetLineWidth(c,n.width); CGContextStrokeEllipseInRect(c,{{p.x-r,p.y-r},{2*r,2*r}});
    }else if(n.type=="burst"){   // Shards, pointed at both ends, long and short in turn.
        CGPoint p=px(s,place(s,n,f)); double k=std::max(0.,value<double>(s,n.id,"scale",f,1.)),span=n.arc[1]-n.arc[0];
        for(int i=0;i<n.strokes;i++){
            double t=(n.arc[0]+span*i/(span>=360?n.strokes:n.strokes-1))*M_PI/180,x=std::cos(t),y=std::sin(t);
            double from=n.radius*k*.3,to=n.radius*k*(i%2?.65:1),wide=from+(to-from)*.4,half=n.width*k/2;
            CGPoint shard[]={{p.x+x*from,p.y+y*from},{p.x+x*wide-y*half,p.y+y*wide+x*half},{p.x+x*to,p.y+y*to},{p.x+x*wide+y*half,p.y+y*wide-x*half}};
            CGContextAddLines(c,shard,4); CGContextClosePath(c); CGContextFillPath(c);
        }
    }else if(n.type=="label")text(c,px(s,place(s,n,f)),n.text,s.h*.035,n.colour,a,true);
    else if(n.type=="block"){CGPoint p=px(s,place(s,n,f));CGContextFillRect(c,{{p.x-n.size[0]*s.w/2,p.y-n.size[1]*s.h/2},{n.size[0]*s.w,n.size[1]*s.h}});}
    else throw std::runtime_error("Cannot draw a "+n.type+" as a graphic: "+n.id);
}
static void marks(CGContextRef c,const Shot& s,int f){   // Only ever in the review pass.
    for(auto& n:s.nodes)if(n.type=="proxy"&&visible(s,n,f)){
        CGPoint p=px(s,place(s,n,f)); ink(c,0x111111,.9); CGContextSetLineWidth(c,3);
        CGPoint cross[]={{p.x-14,p.y},{p.x+14,p.y},{p.x,p.y-14},{p.x,p.y+14}}; CGContextStrokeLineSegments(c,cross,4);
        std::string note=n.id; for(auto k:{"pose","gaze"}){auto v=value<std::string>(s,n.id,k,f,"");if(!v.empty())note+=" | "+v;}
        text(c,{p.x+18,p.y+10},note,s.h*.022,0x111111,1,false);
    }
    text(c,{s.w*.02,s.h*.03},s.id+"  frame "+std::to_string(f)+" / "+std::to_string(s.frames-1),s.h*.028,0x111111,1,false);
}
int main(int argc,char** argv){
    try{
        Shot s=shot_data(); std::string mode=argc>1?argv[1]:"";
        if(mode=="dump"&&argc==3){
            std::stringstream in(argv[2]); std::string one;
            while(std::getline(in,one,','))for(auto& t:s.tracks){
                Value v=at(t,std::stoi(one)); printf("%s\t%s.%s\t",one.c_str(),t.target.c_str(),t.property.c_str());
                if(auto d=std::get_if<double>(&v))printf("%.9f\n",*d);
                else if(auto b=std::get_if<bool>(&v))printf("%s\n",*b?"true":"false");
                else if(auto p=std::get_if<XY>(&v))printf("%.9f,%.9f\n",(*p)[0],(*p)[1]);
                else printf("%s\n",std::get<std::string>(v).c_str());
            }
            return 0;
        }
        if((mode!="composite"&&mode!="review")||argc!=4)throw std::runtime_error("Expected composite|review WIDTH HEIGHT, or dump FRAMES");
        int w=std::stoi(argv[2]),h=std::stoi(argv[3]);
        std::vector<uint8_t> b(size_t(w)*h*4); CGColorSpaceRef space=CGColorSpaceCreateDeviceRGB();
        CGContextRef c=CGBitmapContextCreate(b.data(),w,h,8,w*4,space,kCGImageAlphaPremultipliedLast);
        CGContextScaleCTM(c,double(w)/s.w,double(h)/s.h);
        for(int f=0;f<s.frames;f++){
            std::memset(b.data(),0,b.size());
            for(auto& n:s.nodes)if(mode=="composite"?n.passes&COMPOSITE:(n.passes&REVIEW)&&!(n.passes&CONDITIONING))draw(c,s,n,f);
            if(mode=="review")marks(c,s,f);
            CGContextFlush(c);
            for(size_t i=0;i<b.size();i+=4)if(int a=b[i+3];a&&a<255)for(int k=0;k<3;k++)b[i+k]=uint8_t(std::min(255,(b[i+k]*255+a/2)/a));
            if(fwrite(b.data(),1,b.size(),stdout)!=b.size())throw std::runtime_error("Could not write a frame");
        }
        return 0;
    }catch(const std::exception& e){fprintf(stderr,"%s\n",e.what());return 1;}
}
