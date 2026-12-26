def upsert(rows: list[tuple[int, list[float], dict]]) -> None:
    if not rows:
        return

    name = collection()

    if not client().collection_exists(name):
        client().create_collection(
            collection_name=name,
            vectors_config=qm.VectorParams(
                size=len(rows[0][1]),
                distance=qm.Distance.COSINE
            )
        )

    client().upsert(
        collection_name=name,
        points=[
            qm.PointStruct(
                id=point_id,
                vector=vector,
                payload=payload
            )
            for point_id, vector, payload in rows
        ]
    )