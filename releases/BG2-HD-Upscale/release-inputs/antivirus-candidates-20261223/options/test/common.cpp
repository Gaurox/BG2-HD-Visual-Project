struct lua_State; class SharedState{public:__declspec(dllexport) lua_State*LuaState();__declspec(dllexport) ~SharedState();};
lua_State*SharedState::LuaState(){return (lua_State*)1;} SharedState::~SharedState(){}
