#include <cuda_runtime.h>
#include <chrono>
#include <cstdint>
#include <fstream>
#include <iomanip>
#include <iostream>
#include <sstream>
#include <stdexcept>
#include <thread>
#include <vector>
#define CU(x) do { cudaError_t e=(x); if(e!=cudaSuccess) throw std::runtime_error(std::string(#x)+": "+cudaGetErrorString(e)); } while(0)
using U64=unsigned long long;
constexpr unsigned OLD=0x13579bdf, NEW=0xdeadbeef;
__global__ void prepare(unsigned* t,unsigned* out) {
  for(int i=0;i<32;++i) asm volatile("st.global.wt.u32 [%0],%1;"::"l"(t+i),"r"(OLD):"memory");
  asm volatile("membar.sys;":::"memory");
  for(int i=0;i<32;++i) {unsigned v; asm volatile("ld.global.cg.u32 %0,[%1];":"=r"(v):"l"(t+i):"memory");out[i]=v;}
}
__global__ void core_A(unsigned* t,U64* r) {
 unsigned v;asm volatile("st.global.cg.u32 [%1],%2; membar.gl; membar.gl; ld.global.cg.u32 %0,[%1];":"=r"(v):"l"(t),"r"(NEW):"memory");*r=v;
}
__global__ void core_B(unsigned* t,U64* r) {
 unsigned v;asm volatile("st.global.cg.u32 [%1],%2; membar.gl; discard.global.L2 [%1],128; membar.gl; ld.global.cg.u32 %0,[%1];":"=r"(v):"l"(t),"r"(NEW):"memory");*r=v;
}
#define CHAIN ".reg .pred done; loop: st.u64 [p+8],p; ld.u64 p,[p]; setp.eq.u64 done,p,%3; @!done bra loop; "
#define CORE64(DISC) U64 v, end; asm volatile("{ .reg .u64 p; mov.u64 p,%3; st.u64 [%2],%4; " CHAIN DISC "ld.global.cg.u64 %0,[%2]; mov.u64 %1,p; }":"=l"(v),"=l"(end):"l"(t),"l"(chain),"l"(U64(NEW)):"memory"); *r=v; /* Closure is recorded only after target read. */ chain[1]=end;
__global__ void core_C(unsigned* t,U64* chain,U64* r) { CORE64("") }
__global__ void core_D(unsigned* t,U64* chain,U64* r) { CORE64("discard.global.L2 [%2],128; ") }
std::string hex(U64 v,int width) {std::ostringstream s;s<<std::hex<<std::setfill('0')<<std::setw(width/4)<<v;return s.str();}
int main(int argc,char** argv) {
 const auto start=std::chrono::steady_clock::now();
 auto ms=[&](){return std::chrono::duration<double,std::milli>(std::chrono::steady_clock::now()-start).count();};
 std::ofstream csv,journal;
 int trial=-1;char condition='?';bool saved=false,observed=false;U64 raw=0;std::string init_values;
 auto save=[&](const char* status){csv<<trial<<','<<trial/4<<','<<trial%4<<','<<condition<<','<<(condition=='A'||condition=='B'?32:64)<<','<<(observed?hex(raw,condition=='A'||condition=='B'?32:64):"")<<','<<ms()<<','<<status<<','<<init_values<<'\n';csv.flush();saved=true;if(!csv)throw std::runtime_error("CSV write");};
 auto log=[&](const char* stage){journal<<trial<<','<<ms()<<','<<stage<<'\n';journal.flush();if(!journal)throw std::runtime_error("journal write");};
 try {
  if(argc!=3)throw std::runtime_error("usage: wave1 ORDER_FILE OUTPUT_DIRECTORY (use supervised runner)");
  std::ifstream in(argv[1]);std::vector<char> order;char c;while(in>>c){if(c<'A'||c>'D')throw std::runtime_error("bad condition");order.push_back(c);}if(order.size()!=256)throw std::runtime_error("schedule length");
  for(int b=0;b<64;++b){unsigned mask=0;for(int j=0;j<4;++j)mask|=1u<<(order[b*4+j]-'A');if(mask!=15)throw std::runtime_error("schedule block");}
  std::string dir=argv[2]; if(std::ifstream(dir+"/raw.csv").good())throw std::runtime_error("raw exists");
  csv.open(dir+"/raw.csv");journal.open(dir+"/journal.csv");if(!csv||!journal)throw std::runtime_error("output open");
  csv<<"trial,block,order,condition,width,raw,elapsed_ms,status,init_values\n";csv.flush();log("allocation_begin");
  CU(cudaSetDevice(0));cudaDeviceProp prop;CU(cudaGetDeviceProperties(&prop,0));if(prop.major!=12||prop.minor!=0)throw std::runtime_error("expected sm_120");
  size_t free,total;CU(cudaMemGetInfo(&free,&total));constexpr size_t bytes=776;if(bytes>256*1024*1024||bytes>free/4)throw std::runtime_error("allocation bound");
  unsigned *target,*readback;U64 *chain,*result;
  CU(cudaMalloc(&target,128));CU(cudaMalloc(&chain,512));CU(cudaMalloc(&readback,128));CU(cudaMalloc(&result,8));
  uintptr_t addr[]={uintptr_t(target),uintptr_t(chain),uintptr_t(readback),uintptr_t(result)};size_t sizes[]={128,512,128,8};
  if(addr[0]%128||addr[1]%128)throw std::runtime_error("alignment");
  for(int i=0;i<4;++i)for(int j=i+1;j<4;++j)if(addr[i]<addr[j]+sizes[j]&&addr[j]<addr[i]+sizes[i])throw std::runtime_error("overlap");
  int driver,runtime;CU(cudaDriverGetVersion(&driver));CU(cudaRuntimeGetVersion(&runtime));
  std::ofstream env(dir+"/device.txt");env<<"name="<<prop.name<<"\ndriver="<<driver<<"\nruntime="<<runtime<<"\nfree="<<free<<"\nexplicit_bytes="<<bytes<<'\n';for(int i=0;i<4;++i)env<<"address"<<i<<'='<<addr[i]<<'\n';env.close();if(!env)throw std::runtime_error("env write");
  for(trial=0;trial<256;++trial){
   condition=order[trial];saved=observed=false;init_values.clear();if(ms()>=90000)throw std::runtime_error("time budget");log("chain_prepare");
   U64 host_chain[64]={};for(int i=0;i<4;++i)host_chain[i*16]=addr[1]+((i+1)%4)*128;
   U64 p=addr[1];for(int i=0;i<4;++i){if(p<addr[1]||p>=addr[1]+512||(p-addr[1])%128)throw std::runtime_error("chain index");p=host_chain[(p-addr[1])/8];}if(p!=addr[1])throw std::runtime_error("chain closure");
   CU(cudaMemcpy(chain,host_chain,512,cudaMemcpyHostToDevice));CU(cudaMemset(result,0,8));log("target_prepare");prepare<<<1,1>>>(target,readback);CU(cudaGetLastError());CU(cudaDeviceSynchronize());
   unsigned values[32];CU(cudaMemcpy(values,readback,128,cudaMemcpyDeviceToHost));bool bad=false;for(auto v:values){if(!init_values.empty())init_values+=';';init_values+=hex(v,32);bad|=v!=OLD;}if(bad){save("init_mismatch");throw std::runtime_error("init mismatch");}
   log("core_begin");switch(condition){case 'A':core_A<<<1,1>>>(target,result);break;case 'B':core_B<<<1,1>>>(target,result);break;case 'C':core_C<<<1,1>>>(target,chain,result);break;case 'D':core_D<<<1,1>>>(target,chain,result);break;default:throw std::runtime_error("condition");}
   CU(cudaGetLastError());CU(cudaDeviceSynchronize());CU(cudaMemcpy(&raw,result,8,cudaMemcpyDeviceToHost));observed=true;
   if(condition=='C'||condition=='D'){U64 end;CU(cudaMemcpy(&end,chain+1,8,cudaMemcpyDeviceToHost));if(end!=addr[1]){save("chain_mismatch");throw std::runtime_error("chain closure result");}}
   if((condition=='A'||condition=='C')&&raw!=NEW){save("control_mismatch");throw std::runtime_error("control mismatch");}
   save("ok");log("row_saved");std::this_thread::sleep_for(std::chrono::milliseconds(50));
  }
  CU(cudaFree(target));CU(cudaFree(chain));CU(cudaFree(readback));CU(cudaFree(result));log("complete");if(ms()>=90000)throw std::runtime_error("time budget");return 0;
 }catch(const std::exception& e){if(csv&&trial>=0&&trial<256&&!saved){try{save("execution_error");}catch(...){}}if(journal){journal<<trial<<','<<ms()<<",ERROR:"<<e.what()<<'\n';journal.flush();}std::cerr<<e.what()<<'\n';return 1;}
}
