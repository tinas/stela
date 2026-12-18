#include <arrow/api.h>
#include <fmt/core.h>

int64_t total_spend(const std::shared_ptr<arrow::Int64Array>& spend) {
    int64_t sum = 0;
    for (int64_t i = 0; i < spend->length(); ++i) sum += spend->Value(i);
    fmt::print("rows: {}\n", spend->length());
    return sum;
}
