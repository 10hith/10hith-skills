#pragma once
// Draws the conditioning pass of a shot with the Previz Dashboard engine: plain stand-ins on a flat
// stage before a locked camera, placed so that every node lands on its screen position.
#include "boxes.hpp"
#include "coverage.hpp"
#include "timeline.hpp"

namespace cine {
struct Stage {
    const Shot& s; double far=10;
    double wide() const {return far*36/s.lens;}
    // Nearer layers shrink their offset, so the screen position does not change with depth.
    pv::V at(XY p,double z) const {
        double k=(far-z)/far*wide();
        return {(p[0]-.5)*k,(.5-p[1])*k*s.h/s.w,z};
    }
    double across(double u,double z) const {return u*wide()*(far-z)/far;}
    double down(double u,double z) const {return across(u,z)*s.h/s.w;}
};
inline void ball(pv::Mesh& m,pv::V c,double r,pv::Paint k){
    const int n=8;
    for(int i=0;i<n;i++){
        double a=pv::pi*i/n,b=pv::pi*(i+1)/n;
        double r0=i?r*std::sin(a):0,r1=i+1<n?r*std::sin(b):0;
        m.tube(c+pv::V{0,-r*std::cos(a),0},c+pv::V{0,-r*std::cos(b),0},r0,r1,k,20);
    }
}
inline void figure(pv::Mesh& m,const Stage& g,const Node& n,const Asset& a,int f,double z,pv::Paint paint){
    const Shot& s=g.s;
    auto pose=value<std::string>(s,n.id,"pose",f,"");
    Pose p; if(auto i=a.poses.find(pose);i!=a.poses.end())p=i->second;
    XY c=place(s,n,f); c[0]+=p.shift[0]; c[1]+=p.shift[1];
    double full=g.down(a.size[1],z),r=g.across(a.size[0],z)/2,head=r*.85;
    pv::V foot=g.at({c[0],c[1]+a.size[1]/2},z);
    double angle=p.lean*pv::pi/180;
    pv::V up{std::sin(angle),std::cos(angle),0};
    double top=std::max(full*p.height-2*head,2*r+.01);
    pv::V low=foot+pv::V{0,r,0},high=foot+up*(top-r)+pv::V{0,0,0};
    ball(m,low,r,paint); m.tube(low,high,r,r,paint,24); ball(m,high,r,paint);
    pv::V skull=high+up*(r*.75+head); ball(m,skull,head,paint);
    // The eyes slide toward what the character looks at.
    pv::V look{0,0,1};
    auto gaze=value<std::string>(s,n.id,"gaze",f,"");
    if(!gaze.empty()){
        XY t; bool found=true;
        if(auto i=a.gazes.find(gaze);i!=a.gazes.end())t=i->second;
        else if(auto k=std::find_if(s.nodes.begin(),s.nodes.end(),[&](auto& q){return q.id==gaze;});k!=s.nodes.end())t=place(s,*k,f);
        else found=false;
        if(found){pv::V d=g.at(t,z)-skull;d.z=0;double l=std::sqrt(pv::dot(d,d));if(l>.01)look=pv::unit(d*(.9/l)+pv::V{0,0,1});}
    }
    pv::V side=pv::unit(pv::cross({0,1,0},look)),rise=pv::cross(look,side);
    for(int e:{-1,1}){
        pv::V eye=skull+pv::unit(look+side*(.38*e)+rise*.1)*(head*.92);
        ball(m,eye,head*.27,pv::flat(0xffffff));
        ball(m,eye+pv::unit(look*.8+pv::V{0,0,.6})*(head*.17),head*.15,pv::flat(0x101010));
    }
    if(!p.hand.empty()){
        pv::V from=low+(high-low)*.75+pv::V{0,0,r*.8},to=g.at(place(s,s.node(p.hand),f),z+r);
        m.rod(from,to,r*.2,paint); ball(m,to,r*.27,paint);
    }
}
inline pv::Sequence flat(const Shot& s,const std::string& action,const std::string& look){
    using namespace pv;
    Sequence q; q.title=s.id; q.look=look; q.fps=s.fps; q.width=s.w; q.height=s.h; q.farDepth=20;
    blocking::Cast cast(q);
    std::map<std::string,blocking::Swatch> swatch;
    std::vector<int> need;
    for(auto& n:s.nodes)if((n.passes&CONDITIONING)&&n.type=="proxy"){
        auto w=cast.prop(n.id);
        auto i=s.assets.find(n.asset); unsigned c=i==s.assets.end()?0:i->second.colour;
        if(c)q.colours.back().second=w.colour=c;
        swatch.emplace(n.id,w);
    }
    double wall=60; q.set.quad({-wall,-wall,-3},{wall,-wall,-3},{wall,wall,-3},{-wall,wall,-3},pv::flat(0xc4c4c4));
    q.animate=[s,swatch](Mesh& m,Time t,Camera){
        Stage g{s}; double z=0;
        for(auto& n:s.nodes){
            if(!(n.passes&CONDITIONING))continue;
            z+=.12;
            if(!visible(s,n,t.frame))continue;
            if(n.type=="proxy"){
                auto w=swatch.at(n.id); m.id=w.id;
                auto i=s.assets.find(n.asset); Asset a=i==s.assets.end()?Asset{}:i->second;
                if(n.size[0]>0)a.size=n.size;
                if(a.kind=="character")figure(m,g,n,a,t.frame,z,Paint(w.colour));
                else m.box(g.at(place(s,n,t.frame),z),{g.across(a.size[0],z),g.down(a.size[1],z),.1},Paint(w.colour));
                m.id=32;
            }else if(n.type=="block"){
                m.box(g.at(place(s,n,t.frame),z),{g.across(n.size[0],z),g.down(n.size[1],z),.05},pv::flat(n.colour));
            }else if(n.type=="polyline"){
                for(size_t i=1;i<n.points.size();i++)
                    m.rod(g.at(n.points[i-1],z),g.at(n.points[i],z),g.across(n.width/s.w,z)/2,pv::flat(n.colour));
            }else throw std::runtime_error("Cannot draw a "+n.type+" in the conditioning pass: "+n.id);
        }
    };
    double seconds=double(s.frames)/s.fps,far=Stage{s}.far,mm=s.lens;
    coverage::Edit cut(q);
    cut.to(seconds,(s.frames/2)/double(s.fps),s.id,action,"Locked camera.",
        [=](double){return Camera{{0,0,far},{0,0,0},mm};},[](double){return V{0,0,0};},{"Test the staging","See plan","End of shot",need});
    return q;
}
}
