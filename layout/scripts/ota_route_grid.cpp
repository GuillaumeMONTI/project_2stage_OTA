#include <algorithm>
#include <array>
#include <cstdint>
#include <iostream>
#include <limits>
#include <queue>
#include <tuple>
#include <vector>

// Two-layer grid for the approved OTA. Per-site masks are derived from
// observed fixed metal, capacitor reservations and local routing policy.
int main() {
    int w,h,n,wire_spacing,via_spacing;
    if (!(std::cin>>w>>h>>n>>wire_spacing>>via_spacing)) return 1;
    const int plane=w*h, count=2*plane;
    std::vector<uint32_t> wire(count), via(plane), denied(plane);
    for(auto &m:wire) std::cin>>m;
    for(auto &m:via) std::cin>>m;
    for(auto &m:denied) std::cin>>m;
    std::vector<std::vector<int>> terminals(n);
    for(auto &v:terminals) {
        int size; std::cin>>size; v.resize(size);
        for(int &id:v) std::cin>>id;
    }
    std::vector<uint32_t> coupling(n,0);
    for(auto &m:coupling) {
        if (!(std::cin>>m)) break;
    }
    auto index=[&](int x,int y,int z){return z*plane+y*w+x;};
    auto xyz=[&](int u){return std::array<int,3>{u%w,(u%plane)/w,u/plane};};
    const int inf=std::numeric_limits<int>::max()/4;
    for(int net=0;net<n;++net) {
        auto &ends=terminals[net];
        if(ends.empty()) continue;
        uint32_t bit=1u<<net;
        std::vector<unsigned char> in_tree(count,0);
        std::vector<int> tree{ends.front()};
        in_tree[ends.front()]=1;
        std::vector<std::vector<int>> paths;
        while(ends.size()>1) {
            int best=inf, near=1, anchor=tree.front();
            for(size_t i=1;i<ends.size();++i) {
                auto p=xyz(ends[i]);
                for(int v:tree) {
                    auto q=xyz(v);
                    int d=std::abs(p[0]-q[0])+std::abs(p[1]-q[1])+3*std::abs(p[2]-q[2]);
                    if(d<best){best=d;near=i;anchor=v;}
                }
            }
            int start=ends[near];
            ends.erase(ends.begin()+near);
            if(in_tree[start]) continue;
            // Seek the nearest already routed node first. Retry all tree nodes
            // with unweighted Dijkstra if the preferred anchor is unreachable.
            std::vector<int> prev(count,-1),dist(count,inf);
            int found=-1;
            for(bool fallback:{false,true}) {
                std::fill(dist.begin(),dist.end(),inf);
                auto target=xyz(anchor);
                using QueueEntry=std::tuple<int,int,int>;
                std::priority_queue<QueueEntry,std::vector<QueueEntry>,std::greater<QueueEntry>> pq;
                dist[start]=0;
                pq.emplace(0,0,start);
                while(!pq.empty()) {
                    auto [estimate,g,u]=pq.top();pq.pop();
                    if(g!=dist[u]) continue;
                    if((fallback && in_tree[u]) || u==anchor){found=u;break;}
                    auto p=xyz(u);
                    for(auto d:std::array<std::array<int,3>,5>{{{1,0,0},{-1,0,0},{0,1,0},{0,-1,0},{0,0,1}}}){
                        int x=p[0]+d[0],y=p[1]+d[1],z=p[2]^d[2];
                        if(x<1||x>=w-1||y<1||y>=h-1) continue;
                        int v=index(x,y,z);
                        if((wire[v]&~bit) || (denied[v%plane]&bit)) continue;
                        if(d[2] && (via[u%plane]&~bit)) continue;
                        int cost=d[2]?38:((d[0]&&z==0)||(d[1]&&z==1)?10:16);
                        if(coupling[net]) {
                            const int distance=wire_spacing+2;
                            int penalty=0;
                            for(auto offset:std::array<std::array<int,2>,5>{{{0,0},{distance,0},
                                                                         {-distance,0},{0,distance},{0,-distance}}}) {
                                const int cx=x+offset[0],cy=y+offset[1];
                                if(cx<0 || cx>=w || cy<0 || cy>=h) continue;
                                if(wire[index(cx,cy,z)]&coupling[net]) penalty+=3;
                                if(wire[index(cx,cy,z^1)]&coupling[net]) penalty+=2;
                            }
                            cost+=penalty;
                        }
                        if(g+cost>=dist[v]) continue;
                        prev[v]=u;dist[v]=g+cost;
                        int heuristic=fallback?0:10*(std::abs(x-target[0])+std::abs(y-target[1]));
                        pq.emplace(dist[v]+heuristic,dist[v],v);
                    }
                }
                if(found>=0) break;
            }
            if(found<0) {
                std::cout<<"FAIL "<<net<<' '<<start<<"\n";
                continue;
            }
            std::vector<int> path;
            for(int u=found;;u=prev[u]) {path.push_back(u); if(u==start) break;}
            paths.push_back(path);
            for(size_t i=0;i<path.size();++i) {
                int u=path[i];
                auto p=xyz(u);
                if(!in_tree[u]){in_tree[u]=1;tree.push_back(u);}
                bool cut=i>0 && xyz(path[i-1])[2]!=p[2];
                for(int dy=-via_spacing;dy<=via_spacing;++dy) for(int dx=-via_spacing;dx<=via_spacing;++dx) {
                    int x=p[0]+dx,y=p[1]+dy;
                    if(x<0||x>=w||y<0||y>=h) continue;
                    if(std::abs(dx)<=wire_spacing && std::abs(dy)<=wire_spacing) wire[index(x,y,p[2])]|=bit;
                    via[index(x,y,0)]|=bit;
                    if(cut) {
                        wire[index(x,y,0)]|=bit;wire[index(x,y,1)]|=bit;
                    }
                }
            }
        }
        for(const auto &p:paths) {
            std::cout<<"PATH "<<net;
            for(int u:p) std::cout<<' '<<u;
            std::cout<<"\n";
        }
    }
}
