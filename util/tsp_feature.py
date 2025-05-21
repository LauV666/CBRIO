import sys

import numpy as np
from scipy.spatial.distance import cdist
from scipy import stats
from collections import Counter

header = ('fraction_shorter_mean_distance,mean_tour_length,sum_of_lowest_edge_values,distance_mean,distance_sd,'
          'distance_var,distance_median,distance_varcoeff,distance_min,distance_max,distance_span,distance_skew')


def read_tsp_file(file_path):
    coords = []
    reading_nodes = False
    with open(file_path, 'r') as f:
        lines = f.readlines()
        for line in lines:
            if line.startswith('NODE_COORD_SECTION'):
                reading_nodes = True

            # Read coordinates (when in NODE_COORD_SECTION)
            elif reading_nodes and line and not line.startswith('EOF'):
                parts = line.split()
                if len(parts) == 3:
                    x, y = map(float, parts[1:])
                    coords.append([x, y])

    return np.array(coords)


def calculate_distance_matrix(coords):
    return cdist(coords, coords, metric='euclidean')


def calculate_features(distances):
    n_cities = len(distances)
    dd_length = len(distances) * (n_cities - 1) // 2
    distance_list = distances[np.triu_indices(n_cities, k=1)]

    dist_sum = np.sum(distance_list)
    mean_dist = dist_sum / dd_length

    fraction_shorter_mean_distance = np.sum(distance_list < mean_dist) / dd_length
    mean_tour_length = (2.0 * dist_sum) / (n_cities - 1.0)
    sum_of_lowest_edge_values = np.sum(np.sort(distance_list)[:n_cities])

    distance_mean = np.mean(distance_list)
    distance_sd = np.std(distance_list)
    distance_var = np.var(distance_list)
    distance_median = np.median(distance_list)
    distance_varcoeff = distance_sd / distance_mean
    distance_min = np.min(distance_list)
    distance_max = np.max(distance_list)
    distance_span = distance_max - distance_min
    distance_skew = stats.skew(distance_list)

    return {
        "fraction_shorter_mean_distance": fraction_shorter_mean_distance,
        "mean_tour_length": mean_tour_length,
        "sum_of_lowest_edge_values": sum_of_lowest_edge_values,
        "distance_mean": distance_mean,
        "distance_sd": distance_sd,
        "distance_var": distance_var,
        "distance_median": distance_median,
        "distance_varcoeff": distance_varcoeff,
        "distance_min": distance_min,
        "distance_max": distance_max,
        "distance_span": distance_span,
        "distance_skew": distance_skew,
    }


# def main(file_path):
#     coords = read_tsp_file(file_path)
#     distances = calculate_distance_matrix(coords)
#     features = calculate_features(distances)
#     for feature, value in features.items():
#         print(f"{feature}: {value}")


if __name__ == "__main__":
    ins_path = sys.argv[1]
    outpath = sys.argv[2]
    coords = read_tsp_file(ins_path)
    distances = calculate_distance_matrix(coords)
    features = calculate_features(distances)
    with open(outpath, 'w+') as f:
        f.write(header + '\n')
        result = []
        for key, value in features.items():
            result.append(str(value))
        f.write(','.join(result) + '\n')
