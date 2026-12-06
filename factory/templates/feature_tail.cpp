
int main(int argc, const char* argv[]) {
  JsonTest::Runner runner;
  for (auto& local : local_) {
    runner.add(local);
  }
  return runner.runCommandLine(argc, argv);
}
