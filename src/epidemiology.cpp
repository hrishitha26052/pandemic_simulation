#define PANDEMIC_NO_MAIN
#include "main.cpp"
#include <iomanip>
#include <sstream>

struct EScenario { std::string name; double beta, vaccinated, mask; bool lockdown; };
static std::string quoteCsv(const std::string& v) {
    std::string out="\""; for(char c:v){if(c=='"')out+='"';out+=c;} return out+"\"";
}
int main(int argc,char* argv[]) {
    std::size_t n=500, seedCount=10; std::uint64_t maxDays=300;
    for(int i=1;i<argc;++i){std::string a=argv[i];
        if(a=="--n"&&i+1<argc)n=std::stoull(argv[++i]);
        else if(a=="--days"&&i+1<argc)maxDays=std::stoull(argv[++i]);
        else if(a=="--seeds"&&i+1<argc)seedCount=std::stoull(argv[++i]);
        else {std::cerr<<"Usage: epidemiology [--n 500] [--days 300] [--seeds 10]\n";return 1;}
    }
    if(!n||!maxDays||seedCount<10){std::cerr<<"Use positive N/days and at least 10 seeds.\n";return 1;}
    std::vector<EScenario> scenarios;
    for(double b:{0.02,0.04,0.06,0.08,0.10,0.12}){std::ostringstream s;s<<"beta_"<<std::fixed<<std::setprecision(2)<<b;scenarios.push_back({s.str(),b,0,1,false});}
    for(double v:{0.0,0.2,0.4,0.6,0.8}){std::ostringstream s;s<<"vaccine_"<<std::fixed<<std::setprecision(1)<<v;scenarios.push_back({s.str(),0.08,v,1,false});}
    scenarios.push_back({"intervention_none",0.08,0,1,false});
    scenarios.push_back({"intervention_masks",0.08,0,0.5,false});
    scenarios.push_back({"intervention_lockdown",0.08,0,1,true});
    scenarios.push_back({"intervention_masks_lockdown",0.08,0,0.5,true});
    std::ofstream ts("part_e_timeseries.csv"), out("part_e_summary.csv");
    if(!ts||!out){std::cerr<<"Cannot create Part E CSV files.\n";return 1;}
    ts<<"scenario,seed,day,S,I,R,V,D,beta_eff,lockdown\n";
    out<<"scenario,beta,vaccinated,mask_factor,lockdown,seed,peak_I,peak_fraction,peak_day,total_infected,total_deaths,days\n";
    const std::size_t cells=n*n;
    for(const auto& sc:scenarios) for(std::size_t s=0;s<seedCount;++s){
        const std::uint64_t seed=42+s; Grid cur(cells),next(cells);
        initializeGrid(cur,sc.vaccinated,10,seed); Counts c=countStates(cur);
        std::size_t total=10,peak=10; std::uint64_t peakDay=0,elapsed=0;
        bool locked=false; double be=sc.beta*sc.mask;
        auto row=[&](std::uint64_t d){ts<<quoteCsv(sc.name)<<','<<seed<<','<<d<<','<<c.susceptible<<','<<c.infected<<','<<c.recovered<<','<<c.vaccinated<<','<<c.dead<<','<<be<<','<<(locked?1:0)<<'\n';};
        row(0);
        for(std::uint64_t day=0;day<maxDays&&c.infected>0;++day){
            simulateDay(cur,next,n,day,be,7,0.01,seed);
            for(std::size_t id=0;id<cells;++id)if(cur[id].state==State::Susceptible&&next[id].state==State::Infected)++total;
            cur.swap(next);c=countStates(cur);elapsed=day+1;
            if(c.infected>peak){peak=c.infected;peakDay=elapsed;}
            const double f=static_cast<double>(c.infected)/cells;
            if(sc.lockdown){if(!locked&&f>0.02){locked=true;be=sc.beta*sc.mask*0.3;}else if(locked&&f<0.005){locked=false;be=sc.beta*sc.mask;}}
            row(elapsed);
        }
        out<<quoteCsv(sc.name)<<','<<sc.beta<<','<<sc.vaccinated<<','<<sc.mask<<','<<(sc.lockdown?1:0)<<','<<seed<<','<<peak<<','<<static_cast<double>(peak)/cells<<','<<peakDay<<','<<total<<','<<c.dead<<','<<elapsed<<'\n';
        ts.flush();out.flush();
    }
    std::cout<<"Completed "<<scenarios.size()<<" scenarios x "<<seedCount<<" seeds.\nSaved part_e_timeseries.csv and part_e_summary.csv\n";
}
