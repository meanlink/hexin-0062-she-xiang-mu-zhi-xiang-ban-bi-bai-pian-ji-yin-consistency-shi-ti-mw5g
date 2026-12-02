from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.svm import SVC

from domain.sound_features import features

LABELS = ("clear", "rattle", "damped")


def fit_classifier(rows):
    # 同一次拟合：调用方对复听两路包络与两片试敲共用这一个分类器，
    # 判分空间一致，最近距离才可比。
    classifier = make_pipeline(
        StandardScaler(), SVC(kernel="rbf", C=4, gamma="scale", decision_function_shape="ovr")
    )
    classifier.fit([features(r) for r in rows], [r["label"] for r in rows])
    return classifier


def score_rows(classifier, rows):
    """对每一行返回 (标签, 三类判分 dict, margin)。分类器必须已在调用处 fit 一次。"""
    current = [features(r) for r in rows]
    labels = [str(x) for x in classifier.predict(current)]
    decisions = classifier.decision_function(current)
    classes = list(classifier.classes_)
    scored = []
    for label, values in zip(labels, decisions):
        scores = {name: float(values[classes.index(name)]) for name in LABELS}
        ordered = sorted(scores.values())
        margin = ordered[-1] - ordered[-2]
        scored.append((label, scores, margin))
    return scored


def predict(rows, latest):
    classifier = fit_classifier(rows)
    label, scores, margin = score_rows(classifier, [latest])[0]
    current = features(latest)
    return label, margin, current[1], current[3]
