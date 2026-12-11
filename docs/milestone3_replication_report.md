# Milestone 3 — Redis Replication Experiment

## Objective

Demonstrate Redis primary/replica replication, temporary replication interruption, recovery, and the limitations of replication when the primary fails.

## Configuration

- Primary container: `campus_redis`
- Primary Redis port inside Docker: `6379`
- Primary host port: `6380`
- Replica container: `campus_redis_replica`
- Replica host port: `6381`
- Docker network: `campus-fan-fest_default`
- Redis image: `redis:7`
- Replication mode: asynchronous primary/replica replication
- Automatic failover: not configured

The replica was created as a separate temporary container on the same Docker host.

## Experiment and Results

### 1. Initial replication

The replica reported:

- `role:slave`
- `master_host:campus_redis`
- `master_link_status:up`

A test value was written to the primary:

`SET milestone3_replication_test "Replication is working"`

The replica returned:

`Replication is working`

**Result:** Successful replication was demonstrated.

### 2. Replication interruption

The replica was disconnected from the Docker network using:

`docker network disconnect campus-fan-fest_default campus_redis_replica`

A second value was written to the primary:

`SET milestone3_during_interruption "Written while replica was disconnected"`

The replica did not return this value while disconnected. It retained the earlier test value.

After the interruption was detected, Redis reported:

- `master_link_status:down`
- `master_link_down_since_seconds:103`
- `slave_repl_offset:197`

Docker inspection showed that the replica had no connected networks.

**Result:** The replica retained previously replicated data but could not provide the newer write. This demonstrated stale data during a replication interruption.

### 3. Replica reconnection and recovery

The replica was reconnected using:

`docker network connect campus-fan-fest_default campus_redis_replica`

After reconnection, Redis reported:

- `master_link_status:up`
- `master_sync_in_progress:0`
- `slave_repl_offset:418`

The replica then returned:

`Written while replica was disconnected`

**Result:** The replica reconnected and caught up with the primary.

### 4. Primary failure

The primary was stopped using:

`docker stop campus_redis`

The replica reported:

- `master_link_status:down`
- `master_failover_state:no-failover`

The replica still returned the earlier replicated test value. Its `ROLE` command continued to report `slave`.

**Result:** The replica retained previously replicated data but did not automatically promote itself to primary. Automatic failover was not configured.

### 5. Primary recovery

The primary was restarted:

`docker start campus_redis`

The primary responded to `PING` with:

`PONG`

The replica reconnected and reported:

`master_link_status:up`

Both test values were then verified on both the primary and replica:

- `Replication is working`
- `Written while replica was disconnected`

**Result:** Both test values were available after the controlled primary restart, and replication was re-established.

## Analysis and Limitations

1. Redis replication provided a second copy of data on a separate container.
2. Replication was asynchronous. A replica can temporarily serve stale data or miss recent writes while disconnected.
3. A replica can retain older data during primary failure, but it does not automatically become the primary without a failover mechanism such as Redis Sentinel or Redis Cluster.
4. Replication is not a substitute for backups. Accidental deletion or corruption can also be replicated.
5. Redis replication does not replicate PostgreSQL records. PostgreSQL remains the authoritative persistent database for confirmed reservations in this application.
6. Both containers ran on the same Docker host. This does not protect against host, computer, or disk failure.
7. The experiment used a temporary replica and fictional test keys. It did not change the application's Redis connection settings or PostgreSQL data.

## Conclusion

The experiment successfully demonstrated initial replication, stale reads during disconnection, recovery after reconnection, and the absence of automatic failover when the primary stopped. It also demonstrated that both test values were available after the controlled primary restart.

The experiment illustrates why replication improves availability and data redundancy but does not replace durable backups, independent host protection, or application-level recovery.
