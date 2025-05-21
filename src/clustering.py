import random
import os
import pandas as pd
import numpy as np
from sklearn.preprocessing import StandardScaler
from sklearn.decomposition import PCA
from pyclustering.cluster.gmeans import gmeans
from pyclustering.utils.metric import type_metric, distance_metric
from sklearn.metrics import pairwise_distances_argmin_min

file_path = os.path.abspath(__file__ + '/../..')


def allocate_instances(instances, cluster_labels, algNum):
    # 初始化 train_Set 和 test_Set
    train_Set = {i: [] for i in range(algNum)}
    test_Set = []

    # 统计每个聚类标签的实例
    label_to_instances = {}
    for instance, label in zip(instances, cluster_labels):
        if label not in label_to_instances:
            label_to_instances[label] = []
        label_to_instances[label].append(instance)

    # 遍历每个标签，将实例分配到 train_Set 和 test_Set
    for label, label_instances in label_to_instances.items():
        random.shuffle(label_instances)  # 打乱实例顺序
        num_instances = len(label_instances)
        num_per_subset = num_instances // (algNum + 1)  # 每个 train_Set 子集的实例数量

        # 分配实例到 train_Set
        for i in range(algNum):
            train_Set[i].extend(label_instances[i * num_per_subset:(i + 1) * num_per_subset])

        # 多余的实例加入 test_Set
        remaining = label_instances[algNum * num_per_subset:]
        test_Set.extend(remaining)

    with open(f'{file_path}/output/Init/train_Set', 'w+') as f:
        for key, ins in train_Set.items():
            f.write(f'{ins}\n')

    with open(f'{file_path}/output/Init/test_Set', 'w+') as f:
        f.write(f'{test_Set}\n')

    return train_Set, test_Set


def reassign_small_clusters(features, cluster_labels, min_size):
    """
    对于大小小于 k 的聚类，将其中的实例重新分配到其他聚类。
    """
    # 统计每个聚类的大小
    unique_labels, counts = np.unique(cluster_labels, return_counts=True)
    small_clusters = unique_labels[counts < min_size + 1]
    if len(small_clusters) == 0 or len(unique_labels) <= 1:
        return cluster_labels

    # 提取小聚类中的实例索引
    small_cluster_indices = np.isin(cluster_labels, small_clusters)

    # 提取大聚类中的质心
    large_cluster_indices = ~small_cluster_indices
    large_clusters = unique_labels[counts >= min_size + 1]
    large_features = features[large_cluster_indices]
    large_labels = cluster_labels[large_cluster_indices]

    # 计算大聚类的质心
    centroids = np.array([large_features[large_labels == lbl].mean(axis=0) for lbl in large_clusters])

    # 对小聚类的实例进行重新分配
    small_features = features[small_cluster_indices]
    nearest_centroids, _ = pairwise_distances_argmin_min(small_features, centroids)

    # 更新小聚类实例的标签
    new_labels = cluster_labels.copy()
    small_indices = np.where(small_cluster_indices)[0]
    for idx, nearest_centroid in zip(small_indices, nearest_centroids):
        new_labels[idx] = large_clusters[nearest_centroid]

    return new_labels


# Step 1: 读取文件并提取特征值
def read_feature_file(featureFile):
    # read feature file and training ins
    data = pd.read_csv(featureFile)

    # 提取实例名称和特征值
    instances = data.iloc[:, 0].tolist()  # 第一列为实例名
    features = data.iloc[:, 1:].to_numpy()  # 后续列为特征值

    return instances, features


# Step 2: G-Means 聚类
def gmeans_clustering(features):
    # 标准化特征值
    scaler = StandardScaler()
    scaled_features = scaler.fit_transform(features)

    # 使用 G-Means 聚类
    initial_clusters = 1  # 初始簇数
    metric = distance_metric(type_metric.EUCLIDEAN)  # 使用欧几里得距离
    gmeans_instance = gmeans(scaled_features, k_init=initial_clusters, metric=metric)
    gmeans_instance.process()

    # 返回聚类结果
    clusters = gmeans_instance.get_clusters()

    cluster_labels = np.zeros(len(scaled_features), dtype=int)
    for cluster_id, cluster in enumerate(clusters):
        cluster_labels[cluster] = cluster_id

    return cluster_labels


def get_ins_set(featureFile, k, logFile):
    # 读取文件
    instances, features = read_feature_file(featureFile)

    # 进行 G-Means 聚类
    cluster_labels = gmeans_clustering(features)
    unique_labels, counts = np.unique(cluster_labels, return_counts=True)
    logFile.write(f'init cluster labels: {unique_labels}\n')
    logFile.write(f'init count of labels: {counts}\n')

    # 处理小于 k 的聚类
    final_labels = reassign_small_clusters(features, cluster_labels, k)
    unique_labels, counts = np.unique(final_labels, return_counts=True)
    logFile.write(f'final cluster labels: {unique_labels}\n')
    logFile.write(f'final count of labels: {counts}\n')

    # 分配实例
    train_Set, test_Set = allocate_instances(instances, final_labels, k)
    logFile.write(f'size of each train set is: {[len(item) for key, item in train_Set.items()]}\n')
    logFile.write(f'size of test set is: {len(test_Set)}\n')

    return train_Set, test_Set

# featureFile = '/home/liuwei/cluster/output/instance_feature'
# logFile = open('/home/liuwei/cluster/log.txt','w+')
# get_ins_set(featureFile, 4,logFile)

# perM = np.array([[7.266120910644531250e-01, 7.370557785034179688e-01, 7.972733974456787109e-01, 7.673838138580322266e-01,
#          7.671961784362792969e-01, 6.567907333374023438e-01, 7.464694976806640625e-01, 8.279907703399658203e-01,
#          5.950684547424316406e-01, 6.763885021209716797e-01, 6.554546356201171875e-01, 7.973537445068359375e-01,
#          8.276100158691406250e-01, 8.478596210479736328e-01, 6.570508480072021484e-01, 7.264201641082763672e-01,
#          6.155562400817871094e-01, 6.862115859985351562e-01, 8.482854366302490234e-01, 7.972104549407958984e-01,
#          6.569328308105468750e-01, 6.255533695220947266e-01, 6.268992424011230469e-01, 8.279528617858886719e-01,
#          5.859093666076660156e-01, 7.772159576416015625e-01, 6.565191745758056641e-01, 6.760606765747070312e-01,
#          8.089947700500488281e-01, 6.260385513305664062e-01, 6.371486186981201172e-01, 5.559890270233154297e-01,
#          8.789088726043701172e-01, 8.279678821563720703e-01, 5.552163124084472656e-01, 6.459538936614990234e-01,
#          8.180763721466064453e-01, 6.159796714782714844e-01, 6.458380222320556641e-01, 6.865549087524414062e-01,
#          6.157341003417968750e-01, 8.175289630889892578e-01, 7.875182628631591797e-01, 9.290895462036132812e-01,
#          5.956463813781738281e-01, 7.778778076171875000e-01, 6.562094688415527344e-01, 6.560933589935302734e-01,
#          6.661252975463867188e-01, 6.776404380798339844e-01, 5.153279304504394531e-01, 7.475647926330566406e-01,
#          5.549645423889160156e-01, 9.889578819274902344e-01, 5.960137844085693359e-01, 7.876520156860351562e-01,
#          7.467839717864990234e-01, 6.155498027801513672e-01, 6.368474960327148438e-01, 5.349018573760986328e-01],
#         [6.065752506256103516e-01, 5.959277153015136719e-01, 7.571303844451904297e-01, 6.964497566223144531e-01,
#          7.675788402557373047e-01, 7.163500785827636719e-01, 7.165131568908691406e-01, 6.663923263549804688e-01,
#          5.850026607513427734e-01, 8.478486537933349609e-01, 9.279417991638183594e-01, 5.450427532196044922e-01,
#          6.561050415039062500e-01, 9.485516548156738281e-01, 7.874855995178222656e-01, 7.776949405670166016e-01,
#          6.965563297271728516e-01, 8.891897201538085938e-01, 6.765463352203369141e-01, 6.162285804748535156e-01,
#          7.567455768585205078e-01, 6.867225170135498047e-01, 7.475526332855224609e-01, 7.982733249664306641e-01,
#          5.249581336975097656e-01, 6.266086101531982422e-01, 9.288911819458007812e-01, 9.093317985534667969e-01,
#          5.856437683105468750e-01, 5.663623809814453125e-01, 6.771438121795654297e-01, 6.764686107635498047e-01,
#          7.675945758819580078e-01, 6.767759323120117188e-01, 5.451014041900634766e-01, 6.359050273895263672e-01,
#          7.981100082397460938e-01, 7.467000484466552734e-01, 6.962320804595947266e-01, 5.653047561645507812e-01,
#          6.161763668060302734e-01, 5.350155830383300781e-01, 7.373924255371093750e-01, 7.268450260162353516e-01,
#          7.377412319183349609e-01, 8.882968425750732422e-01, 7.672719955444335938e-01, 5.753142833709716797e-01,
#          7.565796375274658203e-01, 6.960062980651855469e-01, 5.154163837432861328e-01, 9.890444278717041016e-01,
#          7.675178050994873047e-01, 8.794157505035400391e-01, 6.259157657623291016e-01, 8.373727798461914062e-01,
#          6.264069080352783203e-01, 1.010190248489379883e+00, 7.572796344757080078e-01, 5.354468822479248047e-01], [
#             6.063416004180908203e-01, 6.463253498077392578e-01, 6.465516090393066406e-01, 7.170422077178955078e-01,
#             5.656054019927978516e-01, 7.787263393402099609e-01, 6.061072349548339844e-01, 7.966306209564208984e-01,
#             6.069579124450683594e-01, 9.684021472930908203e-01, 8.174245357513427734e-01, 7.781002521514892578e-01,
#             9.596736431121826172e-01, 7.268846035003662109e-01, 9.384179115295410156e-01, 6.364889144897460938e-01,
#             7.065806388854980469e-01, 7.266659736633300781e-01, 9.589755535125732422e-01, 6.267483234405517578e-01,
#             8.382453918457031250e-01, 8.679654598236083984e-01, 6.869175434112548828e-01, 6.468880176544189453e-01,
#             7.063376903533935547e-01, 6.562891006469726562e-01, 1.009983539581298828e+00, 7.067291736602783203e-01,
#             8.684852123260498047e-01, 6.061675548553466797e-01, 7.267537117004394531e-01, 8.983483314514160156e-01,
#             6.365611553192138672e-01, 8.178470134735107422e-01, 6.770629882812500000e-01, 5.351006984710693359e-01,
#             6.871845722198486328e-01, 6.369574069976806641e-01, 7.574141025543212891e-01, 7.673377990722656250e-01,
#             5.853834152221679688e-01, 7.968912124633789062e-01, 7.674393653869628906e-01, 7.474279403686523438e-01,
#             6.458692550659179688e-01, 9.599616527557373047e-01, 6.469583511352539062e-01, 6.363120079040527344e-01,
#             8.991036415100097656e-01, 8.073346614837646484e-01, 5.956673622131347656e-01, 1.020583629608154297e+00,
#             6.968202590942382812e-01, 9.599771499633789062e-01, 6.760907173156738281e-01, 8.482685089111328125e-01,
#             8.276045322418212891e-01, 7.368047237396240234e-01, 7.366631031036376953e-01, 6.361632347106933594e-01], [
#             1.049458265304565430e+00, 8.881616592407226562e-01, 9.075345993041992188e-01, 1.038816690444946289e+00,
#             1.090381145477294922e+00, 1.069404840469360352e+00, 9.382405281066894531e-01, 1.029473543167114258e+00,
#             9.381766319274902344e-01, 1.261265754699707031e+00, 1.180137395858764648e+00, 1.109556913375854492e+00,
#             9.782915115356445312e-01, 1.009473323822021484e+00, 1.300533533096313477e+00, 1.149963140487670898e+00,
#             8.684976100921630859e-01, 9.589569568634033203e-01, 1.029782056808471680e+00, 8.276286125183105469e-01,
#             1.373419761657714844e+00, 9.792661666870117188e-01, 1.039865255355834961e+00, 8.387479782104492188e-01,
#             7.172613143920898438e-01, 1.241317272186279297e+00, 9.587130546569824219e-01, 1.049345016479492188e+00,
#             9.588387012481689453e-01, 1.069857358932495117e+00, 1.271221637725830078e+00, 1.211526870727539062e+00,
#             1.130785226821899414e+00, 1.029836893081665039e+00, 9.790105819702148438e-01, 8.077042102813720703e-01,
#             1.200507402420043945e+00, 9.595952033996582031e-01, 7.664182186126708984e-01, 1.161271095275878906e+00,
#             8.678858280181884766e-01, 8.683817386627197266e-01, 1.009634256362915039e+00, 1.110069751739501953e+00,
#             9.488372802734375000e-01, 1.018832445144653320e+00, 1.200157880783081055e+00, 8.276846408843994141e-01,
#             1.241687774658203125e+00, 1.120211124420166016e+00, 9.386909008026123047e-01, 1.493919372558593750e+00,
#             1.140506505966186523e+00, 1.281819820404052734e+00, 9.986965656280517578e-01, 1.070742368698120117e+00,
#             1.039878606796264648e+00, 1.412754058837890625e+00, 9.693939685821533203e-01, 1.020376205444335938e+00]])
# perM = np.array([[1,2,3],[2,3,4],[3,4,5]])
# logFile = open('/home/liuwei/cluster/log.txt','w+')
# logFile.write(str(perM))
# tmp = perM.copy()
# test = {1:5,2:8,3:0}
# tmp[1] = list(test.values())
# perM = tmp
# print(perM)
# if perM.any() == tmp.any():
#     print(1)
# else:
#     print(0)

# result = calculate_contribution(perM)
# print("Total minimum sum (all solvers):", result["min_total"])
# for i, contribution in enumerate(result["contributions"]):
#     print(f"Minimum sum excluding solver {i}:", contribution)