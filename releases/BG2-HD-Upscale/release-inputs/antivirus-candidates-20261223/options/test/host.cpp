#include <windows.h>
#include <cstdio>
#include <string>
#include <fstream>
#include <sstream>
using S=std::string; using C=const char*(*)(const char*,const S*,int,int,size_t*,int*); C call;
S Q(const char*n,std::initializer_list<S> a={},int b=-1){size_t l=0;int t=0;S v[3];int k=0;for(auto&x:a)v[k++]=x;S f=S("BG2HDOptions_")+n;const char*r=call(f.c_str(),v,k,b,&l,&t);return t==-1?"ABSENT":t==0?"nil":t==1?r:"'"+S(r,l)+"'";}
void put(const char*n,const S&d){std::ofstream(n,std::ios::binary)<<d;} S get(const char*n){std::ifstream f(n,std::ios::binary);if(!f)return "nil";std::stringstream s;s<<f.rdbuf();return s.str();}
void out(const char*n,const S&v){printf("%s=%s\n",n,v.c_str());}
int wmain(int c,wchar_t**a){ wchar_t me[32768];GetModuleFileNameW(0,me,32768);
 auto lua=LoadLibraryW(L"LuaProvider.dll"),com=LoadLibraryW(L"InfinityLoaderCommon.dll"),dll=LoadLibraryW(a[1]); if(!lua||!com||!dll){printf("chargement %lu\n",GetLastError());return 8;}
 char sh[256]{}; ((void(*)(void*))GetProcAddress(dll,"InitBindings"))(sh); ((void(*)())GetProcAddress(dll,"OpenBindings"))(); call=(C)GetProcAddress(lua,"Call");
 if(c>2){out("ini",Q("ReadConfig"));return 0;}
 const char*ini="InfinityEngine-Enhancer.ini",*q="BG2HDOptions-content.request",*res="BG2HDOptions-content.result",*w="BG2HD-ContentWorker.ps1"; for(auto n:{ini,"WeiDU.log",q,res})remove(n);
 out("ini absent",Q("ReadConfig"));out("log absent",Q("ReadInstallLog"));out("save sans ini",Q("SaveConfig",{"a","b"}));
 S d("[A]\r\nx=1\0\xC8 fin\r\n",18);put(ini,d);out("lecture exacte",Q("ReadConfig")=="'"+d+"'"?"oui":"non");
 out("mauvais original",Q("SaveConfig",{"zz","b"}));out("inchange",get(ini)==d?"oui":"non");out("save",Q("SaveConfig",{d,d+"y=2\r\n"}));out("ecrit",get(ini)==d+"y=2\r\n"?"oui":"non");out("save sans argument",Q("SaveConfig"));
 {HANDLE h=CreateFileA(ini,GENERIC_READ,FILE_SHARE_READ,0,OPEN_EXISTING,0,0);out("save verrouille",Q("SaveConfig",{get(ini),"z"}));CloseHandle(h);out("intact",get(ini)==d+"y=2\r\n"?"oui":"non");}
 out("save vide",Q("SaveConfig",{get(ini),""}));out("lecture vide",Q("ReadConfig"));
 put(ini,S(1048576,'a'));out("1 Mio",std::to_string(Q("ReadConfig").size()));out("save trop gros",Q("SaveConfig",{get(ini),S(1048577,'b')}));put(ini,S(1048577,'a'));out("1 Mio + 1",Q("ReadConfig"));
 put("WeiDU.log","log");out("log",Q("ReadInstallLog"));out("sans demande",Q("ReadContentRequest"));put(res,"error");out("erreur",Q("ReadContentRequest"));remove(res);put(q,"bidon");out("demande invalide",Q("ReadContentRequest"));remove(q);
 rename(w,"w");out("sans script",Q("QueueCinematics",{},1));out("demande nettoyee",get(q));rename("w",w);
 out("on",Q("QueueCinematics",{},1));out("contenu",get(q));out("deja en file",Q("QueueCinematics",{},0));out("reprise",Q("ReadContentRequest"));remove(q);out("off",Q("QueueCinematics",{},0));out("contenu",get(q)); return 0;}
