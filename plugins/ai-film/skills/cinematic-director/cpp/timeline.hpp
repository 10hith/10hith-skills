#pragma once
// Nodes and keyed tracks of one shot, evaluated at any frame. No engine, no story words.
// Nothing is remembered between calls, so jumping to a frame gives the same answer as playing to it.
#include <array>
#include <algorithm>
#include <map>
#include <stdexcept>
#include <string>
#include <variant>
#include <vector>

namespace cine {
using XY=std::array<double,2>;
using Value=std::variant<double,bool,XY,std::string>;
enum Pass:unsigned {REVIEW=1,CONDITIONING=2,COMPOSITE=4};

struct Key {int frame; Value value;};
struct Track {std::string target,property,curve; std::vector<Key> keys;};
struct Pose {double lean=0,height=1; XY shift{0,0}; std::string hand;};
struct Asset {std::string kind; unsigned colour=0; XY size{.1,.1};
    std::map<std::string,Pose> poses; std::map<std::string,XY> gazes;};
struct Node {
    std::string id,type,asset,anchor,text;
    XY xy{.5,.5},offset{0,0},size{0,0};   // A stand-in without a size takes the size of its asset.
    std::vector<XY> points;
    double radius=40,width=8;
    int strokes=10; XY arc{0,360};   // Of a burst. Degrees: 0 is right, 90 is up.
    unsigned colour=0xffffff,passes=0;
};
struct Shot {
    std::string id; int fps=24,frames=1,w=1920,h=1080; double lens=35;
    std::vector<Node> nodes; std::vector<Track> tracks; std::map<std::string,Asset> assets;

    const Track* track(const std::string& id,const std::string& property) const {
        for(auto& t:tracks)if(t.target==id&&t.property==property)return &t;
        return nullptr;
    }
    const Node& node(const std::string& id) const {
        for(auto& n:nodes)if(n.id==id)return n;
        throw std::runtime_error("Unknown node "+id);
    }
};

inline double dip(double u){return u*u*(2.70158*u-1.70158);}   // A tenth of the way back before it goes.
inline double ease(const std::string& curve,double u){
    if(curve=="linear")return u;
    if(curve=="ease_in")return u*u;
    if(curve=="ease_out")return 1-(1-u)*(1-u);
    if(curve=="ease_in_out")return u*u*(3-2*u);
    if(curve=="back")return dip(u);
    if(curve=="overshoot")return 1-dip(1-u);
    throw std::runtime_error("Unsupported curve "+curve);
}
// The first and last values hold outside the keys. A step changes on its own frame.
inline Value at(const Track& t,int frame){
    if(frame<=t.keys.front().frame)return t.keys.front().value;
    size_t i=0;
    while(i+1<t.keys.size()&&t.keys[i+1].frame<=frame)++i;
    const Key& a=t.keys[i];
    if(t.curve=="step"||i+1==t.keys.size())return a.value;
    const Key& b=t.keys[i+1];
    double u=ease(t.curve,double(frame-a.frame)/(b.frame-a.frame));
    if(auto p=std::get_if<XY>(&a.value)){
        XY q=std::get<XY>(b.value);
        return XY{(*p)[0]+(q[0]-(*p)[0])*u,(*p)[1]+(q[1]-(*p)[1])*u};
    }
    double x=std::get<double>(a.value);
    return x+(std::get<double>(b.value)-x)*u;
}
template<class T> T value(const Shot& s,const std::string& id,const std::string& property,int frame,T otherwise){
    auto t=s.track(id,property);
    return t?std::get<T>(at(*t,frame)):otherwise;
}
inline XY place(const Shot& s,const Node& n,int frame){
    if(!n.anchor.empty()){
        XY p=place(s,s.node(n.anchor),frame),d=value<XY>(s,n.id,"offset",frame,n.offset);
        return {p[0]+d[0],p[1]+d[1]};
    }
    return value<XY>(s,n.id,"xy",frame,n.xy);
}
inline bool visible(const Shot& s,const Node& n,int frame){return value<bool>(s,n.id,"visible",frame,true);}
}
