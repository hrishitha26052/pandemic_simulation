#define PANDEMIC_NO_MAIN
#include "main.cpp"

#include <algorithm>
#include <chrono>
#include <future>
#include <thread>
#include <vector>

struct SweepSpec {
    std::size_t id;
    double beta;
    double vaccinatedFraction;
    std::uint64_t seed;
};

struct SweepSummary {
    double peakFraction = 0.0;
    std::uint64_t peakDay = 0;
    std::size_t totalInfected = 0;
    std::size_t totalDeaths = 0;
    std::uint64_t days = 0;
};

struct FinishedRun {
    std::size_t id;
    SweepSpec spec;
    SweepSummary summary;
    std::chrono::steady_clock::time_point finishedAt;
};

struct PendingRun {
    std::future<FinishedRun> future;
};

SweepSummary runSweepSimulation(
    std::size_t n,
    std::uint64_t maxDays,
    std::size_t initialInfected,
    const SweepSpec& spec
) {
    const std::size_t cellCount = n * n;
    Grid current(cellCount);
    Grid next(cellCount);
    initializeGrid(current, spec.vaccinatedFraction, initialInfected, spec.seed);

    Counts counts = countStates(current);
    SweepSummary summary;
    summary.totalInfected = initialInfected;
    summary.peakFraction =
        static_cast<double>(counts.infected) / cellCount;
    summary.peakDay = 0;

    for (std::uint64_t day = 0; day < maxDays; ++day) {
        simulateDay(
            current, next, n, day, spec.beta,
            static_cast<std::uint8_t>(7), 0.01, spec.seed
        );

        for (std::size_t id = 0; id < cellCount; ++id) {
            if (current[id].state == State::Susceptible &&
                next[id].state == State::Infected) {
                ++summary.totalInfected;
            }
        }

        current.swap(next);
        counts = countStates(current);
        summary.days = day + 1;

        const double infectedFraction =
            static_cast<double>(counts.infected) / cellCount;
        if (infectedFraction > summary.peakFraction) {
            summary.peakFraction = infectedFraction;
            summary.peakDay = day + 1;
        }

        if (counts.infected == 0) {
            break;
        }
    }

    summary.totalDeaths = counts.dead;
    return summary;
}

int main(int argc, char* argv[]) {
    std::size_t n = 100;
    std::uint64_t maxDays = 50;
    std::size_t initialInfected = 10;
    std::size_t concurrency = 4;
    std::uint64_t timeLimitSeconds = 0;

    for (int i = 1; i < argc; ++i) {
        const std::string arg = argv[i];
        if (arg == "--n" && i + 1 < argc) {
            n = std::stoull(argv[++i]);
        } else if (arg == "--days" && i + 1 < argc) {
            maxDays = std::stoull(argv[++i]);
        } else if (arg == "--initial" && i + 1 < argc) {
            initialInfected = std::stoull(argv[++i]);
        } else if (arg == "--concurrency" && i + 1 < argc) {
            concurrency = std::stoull(argv[++i]);
        } else if (arg == "--time-limit" && i + 1 < argc) {
            timeLimitSeconds = std::stoull(argv[++i]);
        } else {
            std::cerr
                << "Usage: sweep [--n N] [--days DAYS] [--initial I]"
                << " [--concurrency R] [--time-limit SECONDS]\n";
            return 1;
        }
    }

    if (n == 0 || maxDays == 0 || concurrency == 0 ||
        initialInfected > static_cast<std::size_t>(0.4 * n * n)) {
        std::cerr << "Invalid sweep settings." << std::endl;
        return 1;
    }

    const std::vector<double> betas = {0.04, 0.08, 0.12};
    const std::vector<double> vaccinationLevels = {0.0, 0.3, 0.6};
    const std::vector<std::uint64_t> seeds = {42, 43, 44, 45};

    std::vector<SweepSpec> specs;
    for (double beta : betas) {
        for (double vaccinated : vaccinationLevels) {
            for (std::uint64_t seed : seeds) {
                specs.push_back({
                    specs.size() + 1, beta, vaccinated, seed
                });
            }
        }
    }

    std::ofstream csv("sweep_results.csv");
    if (!csv) {
        std::cerr << "Could not open sweep_results.csv." << std::endl;
        return 1;
    }

    csv << "run_id,beta,vaccinated,seed,peak_fraction,peak_day,"
           "total_infected,total_deaths,days\n";

    const auto startTime = std::chrono::steady_clock::now();
    auto timeLimitReached = [&]() {
        if (timeLimitSeconds == 0) {
            return false;
        }
        return std::chrono::steady_clock::now() - startTime >=
            std::chrono::seconds(timeLimitSeconds);
    };

    std::vector<PendingRun> active;
    std::size_t nextRun = 0;
    std::size_t completed = 0;

    while (true) {
        while (!timeLimitReached() &&
               nextRun < specs.size() &&
               active.size() < concurrency) {
            const SweepSpec spec = specs[nextRun++];
            auto future = std::async(
                std::launch::async,
                [=]() {
                    SweepSummary summary = runSweepSimulation(
                        n, maxDays, initialInfected, spec
                    );
                    return FinishedRun{
                        spec.id, spec, summary,
                        std::chrono::steady_clock::now()
                    };
                }
            );
            active.push_back({std::move(future)});
        }

        if (active.empty()) {
            break;
        }

        std::vector<FinishedRun> justFinished;
        std::vector<PendingRun> stillActive;

        for (PendingRun& run : active) {
            if (run.future.wait_for(std::chrono::milliseconds(0)) ==
                std::future_status::ready) {
                justFinished.push_back(run.future.get());
            } else {
                stillActive.push_back(std::move(run));
            }
        }
        active = std::move(stillActive);

        std::sort(
            justFinished.begin(), justFinished.end(),
            [](const FinishedRun& a, const FinishedRun& b) {
                return a.finishedAt < b.finishedAt;
            }
        );

        for (const FinishedRun& result : justFinished) {
            const SweepSummary& s = result.summary;
            csv << result.id << ','
                << result.spec.beta << ','
                << result.spec.vaccinatedFraction << ','
                << result.spec.seed << ','
                << s.peakFraction << ','
                << s.peakDay << ','
                << s.totalInfected << ','
                << s.totalDeaths << ','
                << s.days << '\n';
            csv.flush();

            ++completed;
            std::cout << completed << "/" << specs.size()
                      << " runs done; run " << result.id << " finished."
                      << std::endl;
        }

        if (justFinished.empty()) {
            std::this_thread::sleep_for(std::chrono::milliseconds(5));
        }
    }

    if (nextRun < specs.size()) {
        std::cout << "Runs not started before the time limit:";
        for (std::size_t i = nextRun; i < specs.size(); ++i) {
            std::cout << ' ' << specs[i].id;
        }
        std::cout << std::endl;
    } else {
        std::cout << "All runs completed." << std::endl;
    }

    std::cout << "Results saved to sweep_results.csv" << std::endl;
    return 0;
}
