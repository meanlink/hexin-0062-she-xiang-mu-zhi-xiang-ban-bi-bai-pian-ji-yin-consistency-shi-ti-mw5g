def features(row):
    env = row["envelope"]
    top = max(env)
    onset = env.index(top) / len(env)
    late = sum(env[7:]) / max(sum(env), 1e-9)
    oscillation = sum(abs(x-y) for x,y in zip(env[4:], env[5:]))
    return [row["bass_ratio"], top, onset, late, oscillation]
