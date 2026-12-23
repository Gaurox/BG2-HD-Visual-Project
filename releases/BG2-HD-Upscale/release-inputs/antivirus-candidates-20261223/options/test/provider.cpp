// Faux LuaProvider : les six fonctions utilisees par BG2HDOptions.dll.
#include <map>
#include <string>
#include <vector>
#define X __declspec(dllexport)
struct lua_State; using F=int(*)(lua_State*); struct V{int t;bool b;std::string s;};
static F last; static std::map<std::string,F> fn; static std::vector<V> args,ret;
X void lua_pushcclosure(lua_State*,int(*f)(lua_State*),int){last=f;}
X void lua_setglobal(lua_State*,const char*n){fn[n]=last;}
X const char* lua_pushlstring(lua_State*,const char*s,size_t n){ret.push_back({2,false,std::string(s,n)});return s;}
X void lua_pushboolean(lua_State*,int b){ret.push_back({1,b!=0,""});}
X const char* lua_tolstring(lua_State*,int i,size_t*n){if(i<1||i>(int)args.size()||args[i-1].t!=2)return nullptr;*n=args[i-1].s.size();return args[i-1].s.data();}
X int lua_toboolean(lua_State*,int i){return i>=1&&i<=(int)args.size()&&args[i-1].b;}
extern "C" X const char* Call(const char*n,const std::string*a,int na,int b,size_t*len,int*type){args.clear();ret.clear();if(b>=0)args.push_back({1,b!=0,""});for(int i=0;i<na;i++)args.push_back({2,false,a[i]});
 auto it=fn.find(n); if(it==fn.end()){*type=-1;return "";} int r=it->second((lua_State*)1); if(!r){*type=0;return "";} *type=ret.back().t; if(*type==1)return ret.back().b?"true":"false"; *len=ret.back().s.size(); return ret.back().s.data();}
