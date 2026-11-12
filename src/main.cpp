#include <thread>
#include <condition_variable>
#include <future>
#include <mutex>
#include <queue>
#include <fstream>
#include <algorithm>
#include <numeric>
#include <random>
#include <cstddef>
#include <cstdint>
#include <iostream>
#include <string>
#include <stdexcept>
#include <vector>
#include <cmath>
#include <functional>
#include <memory>
#include <type_traits>
#include <utility>
#include <chrono>

class ThreadPool {
public:
    explicit ThreadPool(std::size_t threadCount) {
        for (std::size_t i = 0; i < threadCount; ++i) {
            workers_.emplace_back([this]() {
                while (true) {
                    std::function<void()> task;
                    {
                        std::unique_lock<std::mutex> lock(mutex_);
                        ready_.wait(lock, [this]() {
                            return stopping_ || !tasks_.empty();
                        });
                        if (stopping_ && tasks_.empty()) {
                            return;
                        }
                        task = std::move(tasks_.front());
                        tasks_.pop();
                    }
                    task();
                }
            });
        }
    }

    ~ThreadPool() {
        {
            std::lock_guard<std::mutex> lock(mutex_);
            stopping_ = true;
        }
        ready_.notify_all();
        for (std::thread& worker : workers_) {
            worker.join();
        }
    }

    template <class Function>
    auto submit(Function function)
        -> std::future<decltype(function())> {
        using Result = decltype(function());
        auto task = std::make_shared<std::packaged_task<Result()>>(
            std::move(function));
        std::future<Result> result = task->get_future();

        {
            std::lock_guard<std::mutex> lock(mutex_);
            tasks_.emplace([task]() { (*task)(); });
        }
        ready_.notify_one();
        return result;
    }

private:
    std::vector<std::thread> workers_;
    std::queue<std::function<void()>> tasks_;
    std::mutex mutex_;
    std::condition_variable ready_;
    bool stopping_ = false;
};
enum class State : std::uint8_t {
    Susceptible,
    Infected,
    Recovered,
    Vaccinated,
    Dead
};

struct Cell {
    State state = State::Susceptible;
    std::uint8_t daysInfected = 0;
};

using Grid = std::vector<Cell>;
struct Counts {
    std::size_t susceptible = 0;
    std::size_t infected = 0;
    std::size_t recovered = 0;
    std::size_t vaccinated = 0;
    std::size_t dead = 0;
};
std::size_t indexOf(std::size_t row, std::size_t col, std::size_t n) {
    return row * n + col;
}

int countInfectedNeighbors(
    const Grid& grid, std::size_t row, std::size_t col, std::size_t n
) {
    int count = 0;

    for (int dr = -1; dr <= 1; ++dr) {
        for (int dc = -1; dc <= 1; ++dc) {
            if (dr == 0 && dc == 0) continue;

            if ((dr == -1 && row == 0) ||
                (dr == 1 && row + 1 == n) ||
                (dc == -1 && col == 0) ||
                (dc == 1 && col + 1 == n)) {
                continue;
            }

            const std::size_t neighborRow =
                dr == -1 ? row - 1 : (dr == 1 ? row + 1 : row);
            const std::size_t neighborCol =
                dc == -1 ? col - 1 : (dc == 1 ? col + 1 : col);

            if (grid[indexOf(neighborRow, neighborCol, n)].state ==
                State::Infected) {
                ++count;
            }
        }
    }

    return count;
}
void initializeGrid(
    Grid& grid,
    double vaccinatedFraction,
    std::size_t initiallyInfected,
    std::uint64_t seed
) {
    std::vector<std::size_t> order(grid.size());
    std::iota(order.begin(), order.end(), 0);

    std::mt19937_64 generator(seed);
    std::shuffle(order.begin(), order.end(), generator);

    const std::size_t vaccinatedCount =
        static_cast<std::size_t>(vaccinatedFraction * grid.size());

    if (initiallyInfected > grid.size() - vaccinatedCount) {
        throw std::invalid_argument("Too many initially infected people");
    }

    for (std::size_t i = 0; i < vaccinatedCount; ++i) {
        grid[order[i]].state = State::Vaccinated;
    }

    for (std::size_t i = vaccinatedCount;
         i < vaccinatedCount + initiallyInfected; ++i) {
        grid[order[i]].state = State::Infected;
    }
}

std::uint64_t mix64(std::uint64_t x) {
    x += 0x9e3779b97f4a7c15ULL;
    x = (x ^ (x >> 30)) * 0xbf58476d1ce4e5b9ULL;
    x = (x ^ (x >> 27)) * 0x94d049bb133111ebULL;
    return x ^ (x >> 31);
}

double rand01(
    std::uint64_t seed,
    std::uint64_t day,
    std::uint64_t cellId,
    std::uint64_t stream
) {
    std::uint64_t h = mix64(seed);
    h = mix64(h ^ mix64(day + 0x632be59bd9b4e019ULL));
    h = mix64(h ^ mix64(cellId + 0x8cb92baa3f3d8dd7ULL));
    h = mix64(h ^ mix64(stream + 0x58f38ded4c72f3a1ULL));
    return static_cast<double>(h >> 11) * (1.0 / 9007199254740992.0);
}

void simulateDay(
    const Grid& current,
    Grid& next,
    std::size_t n,
    std::uint64_t day,
    double betaEff,
    std::uint8_t infectiousDays,
    double mortality,
    std::uint64_t seed
) {
    for (std::size_t row = 0; row < n; ++row) {
        for (std::size_t col = 0; col < n; ++col) {
            const std::size_t id = indexOf(row, col, n);
            const Cell source = current[id];
            Cell target = source;

            if (source.state == State::Susceptible) {
                const int k = countInfectedNeighbors(current, row, col, n);
                const double infectionProbability =
                    1.0 - std::pow(1.0 - betaEff, k);

                if (rand01(seed, day, id, 0) < infectionProbability) {
                    target = {State::Infected, 0};
                }
            } else if (source.state == State::Infected) {
                if (source.daysInfected + 1 >= infectiousDays) {
                    if (rand01(seed, day, id, 1) < mortality) {
                        target = {State::Dead, 0};
                    } else {
                        target = {State::Recovered, 0};
                   }
                } else {
                    target.daysInfected = source.daysInfected + 1;
                }
            }

            next[id] = target;
        }
    }
}
Counts simulateDayParallel(
    const Grid& current,
    Grid& next,
    std::size_t n,
    std::uint64_t day,
    double betaEff,
    std::uint8_t infectiousDays,
    double mortality,
    std::uint64_t seed,
    std::size_t chunkCount,
    const std::string& layout,
    ThreadPool& pool,
const std::string& executor
) {
    if (chunkCount == 0) {
        chunkCount = 1;
    }
    if (chunkCount > n) {
        chunkCount = n;
    }

    std::vector<Counts> localCounts(chunkCount);
    std::vector<std::future<void>> tasks;
    tasks.reserve(chunkCount);
    std::vector<std::thread> dailyWorkers;

    for (std::size_t chunk = 0; chunk < chunkCount; ++chunk) {
                auto work = [&, chunk]() {
                                    std::size_t firstRow = chunk * n / chunkCount;
            std::size_t lastRow = (chunk + 1) * n / chunkCount;
            std::size_t rowStep = 1;
            std::size_t firstCol = 0;
            std::size_t lastCol = n;

            if (layout == "interleaved") {
                firstRow = chunk;
                lastRow = n;
                rowStep = chunkCount;
            } else if (layout == "blocks") {
                const std::size_t blockRows =
                    static_cast<std::size_t>(std::sqrt(
                        static_cast<double>(chunkCount)));
                const std::size_t baseBlocks = chunkCount / blockRows;
                const std::size_t extraBlocks = chunkCount % blockRows;

                std::size_t blockRow = 0;
                while (blockRow + 1 < blockRows &&
                       chunk >= (blockRow + 1) * baseBlocks +
                           ((blockRow + 1 < extraBlocks)
                                ? blockRow + 1 : extraBlocks)) {
                    ++blockRow;
                }

                const std::size_t blocksBefore =
                    blockRow * baseBlocks +
                    (blockRow < extraBlocks ? blockRow : extraBlocks);
                const std::size_t blocksInRow =
                    baseBlocks + (blockRow < extraBlocks ? 1 : 0);
                const std::size_t blockCol = chunk - blocksBefore;

                firstRow = blockRow * n / blockRows;
                lastRow = (blockRow + 1) * n / blockRows;
                firstCol = blockCol * n / blocksInRow;
                lastCol = (blockCol + 1) * n / blocksInRow;
            }
            Counts& counts = localCounts[chunk];

            for (std::size_t row = firstRow; row < lastRow; row += rowStep) {
                for (std::size_t col = firstCol; col < lastCol; ++col) {
                    const std::size_t id = indexOf(row, col, n);
                    const Cell source = current[id];
                    Cell target = source;

                    if (source.state == State::Susceptible) {
                        const int k = countInfectedNeighbors(current, row, col, n);
                        const double probability =
                            1.0 - std::pow(1.0 - betaEff, k);
                        if (rand01(seed, day, id, 0) < probability) {
                            target = {State::Infected, 0};
                        }
                    } else if (source.state == State::Infected) {
                        if (source.daysInfected + 1 >= infectiousDays) {
                            if (rand01(seed, day, id, 1) < mortality) {
                                target = {State::Dead, 0};
                            } else {
                                target = {State::Recovered, 0};
                            }
                        } else {
                            target.daysInfected = source.daysInfected + 1;
                        }
                    }

                    next[id] = target;

                    switch (target.state) {
                        case State::Susceptible: ++counts.susceptible; break;
                        case State::Infected:    ++counts.infected; break;
                        case State::Recovered:   ++counts.recovered; break;
                        case State::Vaccinated:  ++counts.vaccinated; break;
                        case State::Dead:        ++counts.dead; break;
                    }
                }
            }
        };
            if (executor == "pool") {
                tasks.push_back(pool.submit(std::move(work)));
            } else if (executor == "per-day") {
                dailyWorkers.emplace_back(std::move(work));
            } else {
                work();
            }
    }

        for (std::future<void>& task : tasks) {
        task.get();
    }
    for (std::thread& chunk : dailyWorkers) {
        chunk.join();
    }
    Counts total;
    for (const Counts& counts : localCounts) {
        total.susceptible += counts.susceptible;
        total.infected += counts.infected;
        total.recovered += counts.recovered;
        total.vaccinated += counts.vaccinated;
        total.dead += counts.dead;
    }
    return total;
}
Counts countStates(const Grid& grid) {
    Counts counts;

    for (const Cell& cell : grid) {
        switch (cell.state) {
            case State::Susceptible: ++counts.susceptible; break;
            case State::Infected:    ++counts.infected;    break;
            case State::Recovered:   ++counts.recovered;   break;
            case State::Vaccinated:  ++counts.vaccinated;  break;
            case State::Dead:        ++counts.dead;        break;
        }
    }

    return counts;
}
std::uint64_t gridChecksum(const Grid& grid) {
    std::uint64_t hash = 0x243f6a8885a308d3ULL;

    for (std::size_t id = 0; id < grid.size(); ++id) {
        const std::uint64_t cellValue =
            static_cast<std::uint64_t>(grid[id].state) |
            (static_cast<std::uint64_t>(grid[id].daysInfected) << 8);

        hash = mix64(hash ^ cellValue ^ mix64(id));
    }

    return hash;
}
bool writeSnapshot(
    const Grid& grid,
    std::size_t n,
    std::uint64_t day,
    int ioLatencyMs
) {
    if (ioLatencyMs > 0) {
        std::this_thread::sleep_for(std::chrono::milliseconds(ioLatencyMs));
    }

    const std::string filename =
        "snapshot_day_" + std::to_string(day) + ".ppm";
    std::ofstream image(filename);
    if (!image) {
        std::cerr << "Could not write " << filename << std::endl;
        return false;
    }

    image << "P3\n" << n << " " << n << "\n255\n";

    for (std::size_t row = 0; row < n; ++row) {
        for (std::size_t col = 0; col < n; ++col) {
            const Cell& cell = grid[indexOf(row, col, n)];
            int red = 220;
            int green = 220;
            int blue = 220;

            switch (cell.state) {
                case State::Susceptible: red = 220; green = 220; blue = 220; break;
                case State::Infected:    red = 230; green = 30;  blue = 30;  break;
                case State::Recovered:   red = 30;  green = 170; blue = 50;  break;
                case State::Vaccinated: red = 30;  green = 80;  blue = 220; break;
                case State::Dead:        red = 20;  green = 20;  blue = 20;  break;
            }

            image << red << ' ' << green << ' ' << blue << '\n';
        }
    }

    return static_cast<bool>(image);
}
#ifndef PANDEMIC_NO_MAIN
int main(int argc, char* argv[]) {
    double simulationSeconds = 0.0;
    auto timedSimulateDay = [&](auto&&... args) {
        const auto start = std::chrono::steady_clock::now();
        Counts result = simulateDayParallel(
            std::forward<decltype(args)>(args)...);
        simulationSeconds += std::chrono::duration<double>(
            std::chrono::steady_clock::now() - start).count();
        return result;
    };

    std::size_t n = 10;
    std::size_t days = 30;
double beta = 0.08;
double maskFactor = 1.0;
double lockdownFactor = 0.3;
double thetaOn = 0.02;
double thetaOff = 0.005;
std::size_t infectiousDays = 7;
double mortality = 0.01;
std::size_t initialInfected = 10;
double vaccinatedFraction = 0.0;
std::uint64_t seed = 42;
std::size_t threadCount = 1;
std::size_t chunkCount = 0;
    std::size_t snapshotEvery = 0;
    std::size_t maxPendingWrites = 2;
    int ioLatencyMs = 0;
    std::string snapshotMode = "blocking";
std::string executor = "pool";
std::string layout = "strips";
    bool fixedDays = false;

    for (int i = 1; i < argc; ++i) {
        const std::string arg = argv[i];

        if (arg == "--n" && i + 1 < argc) {
            n = std::stoull(argv[++i]);
        } else if (arg == "--days" && i + 1 < argc) {
            days = std::stoull(argv[++i]);
        } else if (arg == "--beta" && i + 1 < argc) {
            beta = std::stod(argv[++i]);
        } else if (arg == "--mask" && i + 1 < argc) {
            maskFactor = std::stod(argv[++i]);
        } else if (arg == "--lockdown-factor" && i + 1 < argc) {
            lockdownFactor = std::stod(argv[++i]);
        } else if (arg == "--theta-on" && i + 1 < argc) {
            thetaOn = std::stod(argv[++i]);
        } else if (arg == "--theta-off" && i + 1 < argc) {
            thetaOff = std::stod(argv[++i]);
        } else if (arg == "--infectious-days" && i + 1 < argc) {
            infectiousDays = std::stoull(argv[++i]);
        } else if (arg == "--mortality" && i + 1 < argc) {
            mortality = std::stod(argv[++i]);
        } else if (arg == "--initial" && i + 1 < argc) {
            initialInfected = std::stoull(argv[++i]);
        } else if (arg == "--vaccinated" && i + 1 < argc) {
            vaccinatedFraction = std::stod(argv[++i]);
        } else if (arg == "--seed" && i + 1 < argc) {
            seed = std::stoull(argv[++i]);
        } else if (arg == "--threads" && i + 1 < argc) {
            threadCount = std::stoull(argv[++i]);
        } else if (arg == "--executor" && i + 1 < argc) {
            executor = argv[++i];
        } else if (arg == "--chunks" && i + 1 < argc) {
            chunkCount = std::stoull(argv[++i]);
        } else if (arg == "--snapshot-every" && i + 1 < argc) {
            snapshotEvery = std::stoull(argv[++i]);
        } else if (arg == "--max-pending-writes" && i + 1 < argc) {
            maxPendingWrites = std::stoull(argv[++i]);
        } else if (arg == "--io-latency" && i + 1 < argc) {
            ioLatencyMs = std::stoi(argv[++i]);
        } else if (arg == "--snapshot-mode" && i + 1 < argc) {
            snapshotMode = argv[++i];
        } else if (arg == "--layout" && i + 1 < argc) {
            layout = argv[++i];
        } else if (arg == "--fixed-days") {
            fixedDays = true;
        } else {
            std::cerr << "Usage: pandemic [--n N] [--days DAYS]" << std::endl;
            return 1;
        }
    }

    if (chunkCount == 0) chunkCount = threadCount;
    if (threadCount == 0 || chunkCount == 0) {
        std::cerr << "Threads and chunks must be positive." << std::endl;
        return 1;
    }
    if (executor != "pool" && executor != "per-day" &&
        executor != "sequential") {
        std::cerr << "--executor must be pool, per-day, or sequential."
                  << std::endl;
        return 1;
    }
    if (layout != "strips" && layout != "blocks" &&
        layout != "interleaved") {
        std::cerr << "--layout must be strips, blocks, or interleaved."
                  << std::endl;
        return 1;
    }
     if (ioLatencyMs < 0 ||
        (snapshotMode != "blocking" && snapshotMode != "async") ||
        (snapshotMode == "async" && maxPendingWrites == 0)) {
        std::cerr << "Invalid snapshot mode, latency, or pending-write limit."
                  << std::endl;
        return 1;
    }
    if (n == 0 || days == 0) {

        std::cerr << "N and days must be positive." << std::endl;
        return 1;
    }

    if (!std::isfinite(beta) || beta < 0.0 || beta > 1.0 ||
        !std::isfinite(mortality) || mortality < 0.0 || mortality > 1.0 ||
        !std::isfinite(vaccinatedFraction) ||
        vaccinatedFraction < 0.0 || vaccinatedFraction > 1.0 ||
        !std::isfinite(maskFactor) || maskFactor < 0.0 || maskFactor > 1.0 ||
        !std::isfinite(lockdownFactor) || lockdownFactor < 0.0 || lockdownFactor > 1.0 ||
        !std::isfinite(thetaOn) || thetaOn < 0.0 || thetaOn > 1.0 ||
        !std::isfinite(thetaOff) || thetaOff < 0.0 || thetaOff > 1.0 ||
        thetaOff > thetaOn) {
        std::cerr << "beta, mortality, vaccination, and mask values must be between 0 and 1."
                  << std::endl;
        return 1;
    }

    if (infectiousDays == 0 || infectiousDays > 255) {
        std::cerr << "infectious-days must be between 1 and 255."
                  << std::endl;
        return 1;
    }

    const std::size_t cellCount = n * n;
    const std::size_t vaccinatedForValidation =
        static_cast<std::size_t>(vaccinatedFraction * cellCount);
    if (initialInfected > cellCount - vaccinatedForValidation) {
        std::cerr << "initial infections exceed the susceptible population."
                  << std::endl;
        return 1;
    }

    std::cout << "Hash sample: " << rand01(42, 1, 17, 0) << std::endl;
    Grid current(n * n);
    Grid next(n * n);
    initializeGrid(current, vaccinatedFraction, initialInfected, seed);
    std::size_t infectedCount = 0;
    std::size_t vaccinatedCount = 0;
    for (const Cell& cell : current) {
        if (cell.state == State::Infected) {
            ++infectedCount;
        } else if (cell.state == State::Vaccinated) {
            ++vaccinatedCount;
        }
    }
    std::cout << "Initially infected: " << infectedCount << std::endl;
    std::cout << "Vaccinated: " << vaccinatedCount << std::endl;
    std::ofstream csv("daily.csv");
    csv << "day,S,I,R,V,D,beta_eff,checksum" << std::endl;
    ThreadPool pool(executor == "pool" ? threadCount : 1);
    std::vector<std::future<bool>> pendingWrites;

    auto saveSnapshot = [&](std::uint64_t snapshotDay) {
        if (snapshotMode == "blocking") {
            if (!writeSnapshot(current, n, snapshotDay, ioLatencyMs)) {
                std::cerr << "Snapshot failed for day " << snapshotDay << std::endl;
            }
            return;
        }

        while (pendingWrites.size() >= maxPendingWrites) {
            if (!pendingWrites.front().get()) {
                std::cerr << "Snapshot failed." << std::endl;
            }
            pendingWrites.erase(pendingWrites.begin());
        }

        Grid snapshot = current;
        pendingWrites.push_back(std::async(
            std::launch::async,
            [snapshot = std::move(snapshot), n, snapshotDay, ioLatencyMs]() {
                return writeSnapshot(snapshot, n, snapshotDay, ioLatencyMs);
            }
        ));
    };

    double betaEff = beta * maskFactor;
    bool lockdownActive = false;
    const double betaUsedOnDayOne = betaEff;
    std::size_t daysRun = 0;

    timedSimulateDay(current, next, n, 0, betaEff,
                static_cast<std::uint8_t>(infectiousDays), mortality, seed, chunkCount, layout, pool, executor);

    std::size_t infectedAfterOneDay = 0;
    for (const Cell& cell : next) {
        if (cell.state == State::Infected) {
            ++infectedAfterOneDay;
        }
    }
    std::cout << "Infected after one day: "
              << infectedAfterOneDay << std::endl;

    current.swap(next);
    daysRun = 1;
    const Counts dayOne = countStates(current);
    const double dayOneFraction =
        static_cast<double>(dayOne.infected) / cellCount;
    if (dayOneFraction > thetaOn) {
        lockdownActive = true;
        betaEff *= lockdownFactor;
    }
csv << 1 << ','
    << dayOne.susceptible << ','
    << dayOne.infected << ','
    << dayOne.recovered << ','
    << dayOne.vaccinated << ','
    << dayOne.dead << ','
    << betaUsedOnDayOne << ','
    << gridChecksum(current) << std::endl;
    if (snapshotEvery > 0 && 1 % snapshotEvery == 0) {
        saveSnapshot(1);
    }
for (std::uint64_t day = 1; day < days; ++day) {
        if (!fixedDays && dayOne.infected == 0) {
            break;
        }
                                timedSimulateDay(current, next, n, day, betaEff,
                            static_cast<std::uint8_t>(infectiousDays), mortality, seed, chunkCount, layout, pool, executor);
        current.swap(next);

        const Counts daily = countStates(current);
        daysRun = day + 1;
        csv << (day + 1) << ','
            << daily.susceptible << ','
            << daily.infected << ','
            << daily.recovered << ','
            << daily.vaccinated << ','
            << daily.dead << ','
            << betaEff << ','
            << gridChecksum(current) << std::endl;
        const std::uint64_t completedDay = day + 1;
        if (snapshotEvery > 0 && completedDay % snapshotEvery == 0) {
            saveSnapshot(completedDay);
        }
        const double infectedFraction =
            static_cast<double>(daily.infected) / cellCount;

        if (!lockdownActive && infectedFraction > thetaOn) {
            lockdownActive = true;
            betaEff *= lockdownFactor;
        } else if (lockdownActive && infectedFraction < thetaOff) {
            lockdownActive = false;
            betaEff = beta * maskFactor;
        }
        if (!fixedDays && daily.infected == 0) {
            break;
        }
    }

    std::size_t infectedAfter30Days = 0;
    for (const Cell& cell : current) {
        if (cell.state == State::Infected) {
            ++infectedAfter30Days;
        }
    }
        std::cout << "Infected after " << daysRun << " days: "
              << infectedAfter30Days << std::endl;
    const Counts finalCounts = countStates(current);
    std::cout << "Final S/I/R/V/D: "
              << finalCounts.susceptible << "/"
              << finalCounts.infected << "/"
              << finalCounts.recovered << "/"
              << finalCounts.vaccinated << "/"
              << finalCounts.dead << std::endl;
        for (std::future<bool>& write : pendingWrites) {
        if (!write.get()) {
            std::cerr << "Snapshot failed." << std::endl;
        }
    }
std::cout << "Simulation-only seconds: "<< simulationSeconds << std::endl;
std::cout << "Final checksum: " << gridChecksum(current) << std::endl;
        std::cout << "Created two grids with "
              << current.size() << " cells each." << std::endl;
    return 0;
}
#endif
