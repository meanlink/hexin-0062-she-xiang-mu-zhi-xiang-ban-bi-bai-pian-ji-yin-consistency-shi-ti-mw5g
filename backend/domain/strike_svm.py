from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.svm import SVC

from domain.sound_features import features


def predict(rows, latest):
    classifier = make_pipeline(StandardScaler(), SVC(kernel="rbf", C=4, gamma="scale", decision_function_shape="ovr"))
    classifier.fit([features(r) for r in rows], [r["label"] for r in rows])
    current = features(latest)
    label = str(classifier.predict([current])[0])
    scores = sorted(classifier.decision_function([current])[0])
    return label, float(scores[-1]-scores[-2]), current[1], current[3]
