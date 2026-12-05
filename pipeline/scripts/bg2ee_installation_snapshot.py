"""Archive and redeploy local BG2EE installations on Windows."""

import argparse
from datetime import datetime
from decimal import Decimal
import hashlib
import json
import os
from pathlib import Path
import shutil
import stat
import tarfile
from uuid import uuid4


CHUNK_SIZE = 8 * 1024 * 1024
COPIES = ("vanilla", "dev")


def inventory(root):
    files = {}
    pending = [(".", root)]
    while pending:
        relative, directory = pending.pop()
        info = directory.stat(follow_symlinks=False)
        if info.st_file_attributes & stat.FILE_ATTRIBUTE_REPARSE_POINT:
            raise RuntimeError(f"Point de jonction ou lien symbolique : {directory}")
        files[relative] = info
        with os.scandir(directory) as children:
            for entry in children:
                name = entry.name if relative == "." else f"{relative}/{entry.name}"
                info = entry.stat(follow_symlinks=False)
                if info.st_file_attributes & stat.FILE_ATTRIBUTE_REPARSE_POINT:
                    raise RuntimeError(f"Point de jonction ou lien symbolique : {entry.path}")
                if stat.S_ISDIR(info.st_mode):
                    pending.append((name, Path(entry.path)))
                elif stat.S_ISREG(info.st_mode):
                    files[name] = info
                else:
                    raise RuntimeError(f"Type de fichier non gere : {entry.path}")
    return files


def file_stamp(info):
    return info.st_ino, info.st_size, info.st_mtime_ns, info.st_file_attributes


class ArchiveWriter:
    def __init__(self, stream):
        self.stream = stream
        self.sha256 = hashlib.sha256()

    def write(self, data):
        written = self.stream.write(data)
        if written != len(data):
            raise OSError("Ecriture incomplete de l'archive")
        self.sha256.update(data)
        return written

    def tell(self):
        return self.stream.tell()


def file_sha256(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def create_archive(source, archive):
    if not (source / "Baldur.exe").is_file() or not (source / "chitin.key").is_file():
        raise RuntimeError(f"Dossier BG2EE incomplet : {source}")
    before = inventory(source)
    partial = archive.with_suffix(".tar.partial")
    links = 0
    print(f"Archivage de {source} ({len(before):,} entrees)", flush=True)
    with partial.open("xb") as stream:
        writer = ArchiveWriter(stream)
        with tarfile.open(
            fileobj=writer, mode="w", format=tarfile.PAX_FORMAT, copybufsize=CHUNK_SIZE
        ) as tar:
            # A directory is stored before its descendants. The first path for
            # each NTFS file ID owns the data and later paths are hard links.
            for index, name in enumerate(sorted(before), 1):
                path = source / name
                info = tar.gettarinfo(str(path), arcname=name)
                seconds, nanoseconds = divmod(before[name].st_mtime_ns, 1_000_000_000)
                info.pax_headers["mtime"] = f"{seconds}.{nanoseconds:09d}"
                if info.isfile():
                    with path.open("rb") as data:
                        tar.addfile(info, data)
                else:
                    tar.addfile(info)
                    links += info.islnk()
                if index % 20_000 == 0:
                    print(f"  {index:,}/{len(before):,} entrees", flush=True)
    after = inventory(source)
    if before.keys() != after.keys() or any(
        file_stamp(info) != file_stamp(after[name]) for name, info in before.items()
    ):
        raise RuntimeError(f"Le dossier a change pendant la sauvegarde : {source}")
    print(f"Relecture SHA-256 de {partial.name}", flush=True)
    if file_sha256(partial) != writer.sha256.hexdigest():
        raise RuntimeError(f"SHA-256 different apres relecture : {partial}")
    archive_size = partial.stat().st_size
    partial.rename(archive)
    regular = [info for info in before.values() if stat.S_ISREG(info.st_mode)]
    return {
        "source": str(source),
        "archive": archive.name,
        "archive_bytes": archive_size,
        "sha256": writer.sha256.hexdigest(),
        "source_bytes": sum(info.st_size for info in regular),
        "files": len(regular),
        "directories": len(before) - len(regular),
        "internal_hardlinks": links,
    }


def backup(args):
    output = args.output.resolve()
    sources = {
        name: source.resolve(strict=True)
        for name in COPIES
        if (source := getattr(args, name)) is not None
    }
    if not sources:
        raise RuntimeError("Indiquez au moins une source avec --dev ou --vanilla.")
    for source in sources.values():
        if output.is_relative_to(source):
            raise RuntimeError(f"Destination situee dans le dossier a sauvegarder : {output}")
    output.mkdir(parents=True, exist_ok=False)
    result = {"schema": 1, "completed_at": None, "copies": {}}
    for name, source in sources.items():
        result["copies"][name] = create_archive(source, output / f"{name}.tar")
    shutil.copyfile(Path(__file__), output / "bg2ee_installation_snapshot.py")
    result["completed_at"] = datetime.now().astimezone().isoformat()
    marker = output / "completed.json.partial"
    marker.write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    marker.rename(output / "completed.json")
    print(f"Sauvegarde verifiee : {output}", flush=True)


def load_snapshot(path):
    with (path / "completed.json").open(encoding="utf-8") as stream:
        snapshot = json.load(stream)
    copies = snapshot.get("copies")
    if (snapshot.get("schema") != 1 or not snapshot.get("completed_at")
            or not isinstance(copies, dict) or not copies or copies.keys() - COPIES):
        raise RuntimeError(f"Sauvegarde incomplete ou inconnue : {path}")
    return copies


def verified_archive(path, copy, record):
    archive = path / f"{copy}.tar"
    print(f"Verification SHA-256 de {archive}", flush=True)
    if archive.stat().st_size != record["archive_bytes"] or file_sha256(archive) != record["sha256"]:
        raise RuntimeError(f"Archive endommagee : {archive}")
    return archive


def verify(args):
    records = load_snapshot(args.snapshot)
    for name, record in records.items():
        verified_archive(args.snapshot, name, record)
    print("Les archives du recu correspondent au controle SHA-256.")


def unpack(archive, stage, record):
    with tarfile.open(archive, "r:", copybufsize=CHUNK_SIZE) as tar:
        members = tar.getmembers()
        tar.extractall(stage, members=members, filter="data")
        for member in reversed(members):
            target = stage / member.name
            if member.islnk():
                if not target.samefile(stage / member.linkname):
                    raise RuntimeError(f"Lien physique NTFS non retabli : {target}")
            else:
                # The tarfile extractor converts PAX timestamps to floats.
                # Restore the original Windows ticks using the decimal PAX value.
                timestamp = Decimal(member.pax_headers.get("mtime", str(member.mtime)))
                nanoseconds = int(timestamp * 1_000_000_000)
                os.utime(target, ns=(target.stat().st_atime_ns, nanoseconds))

    written = inventory(stage)
    files = [info for info in written.values() if stat.S_ISREG(info.st_mode)]
    if len(files) != record["files"] or len(written) - len(files) != record["directories"]:
        raise RuntimeError(f"Inventaire restaure incomplet : {stage}")
    if sum(info.st_size for info in files) != record["source_bytes"]:
        raise RuntimeError(f"Taille restauree differente : {stage}")


def restore(args):
    snapshot = args.snapshot.resolve(strict=True)
    records = load_snapshot(snapshot)
    if args.copy not in records:
        raise RuntimeError(f"Copie {args.copy} absente de la sauvegarde : {snapshot}")
    record = records[args.copy]
    target = args.destination or Path(record["source"])
    destination = target.parent.resolve(strict=True) / target.name
    if snapshot.is_relative_to(destination) or destination.is_relative_to(snapshot):
        raise RuntimeError("La restauration et la sauvegarde doivent rester dans des dossiers distincts.")

    existing = destination.is_dir()
    if destination.exists() or destination.is_symlink():
        if not existing or destination.stat(follow_symlinks=False).st_file_attributes & stat.FILE_ATTRIBUTE_REPARSE_POINT:
            raise RuntimeError(f"La destination n'est pas un dossier ordinaire : {destination}")
        if not args.replace:
            raise RuntimeError(f"Dossier deja present : {destination}. Utilisez --replace pour le conserver a cote.")
    if shutil.disk_usage(destination.parent).free < record["archive_bytes"]:
        raise RuntimeError(f"Espace insuffisant pour extraire l'archive pres de {destination}")

    archive = verified_archive(snapshot, args.copy, record)
    run = uuid4().hex[:12]
    stage = destination.parent / f".bg2ee-restore-{args.copy}-{run}"
    stage.mkdir()
    print(f"Extraction et verification dans {stage}", flush=True)
    unpack(archive, stage, record)

    previous = None
    if existing:
        previous = destination.parent / f"{destination.name}.avant-restauration-{run}"
        destination.rename(previous)
        print(f"Ancien dossier conserve : {previous}", flush=True)
    try:
        stage.rename(destination)
    except OSError:
        if previous is not None and not destination.exists():
            previous.rename(destination)
        raise
    print(f"Dossier restaure : {destination}", flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="action", required=True)
    create = commands.add_parser("backup", help="archiver et verifier les dossiers indiques")
    create.add_argument("--dev", type=Path)
    create.add_argument("--vanilla", type=Path)
    create.add_argument("--output", type=Path, required=True)
    create.set_defaults(handler=backup)
    check = commands.add_parser("verify", help="relire les archives du recu et verifier leur SHA-256")
    check.add_argument("--snapshot", type=Path, required=True)
    check.set_defaults(handler=verify)
    deploy = commands.add_parser("restore", help="restaurer une copie dans un dossier distinct")
    deploy.add_argument("--snapshot", type=Path, required=True)
    deploy.add_argument("--copy", choices=COPIES, required=True)
    deploy.add_argument("--destination", type=Path)
    deploy.add_argument("--replace", action="store_true", help="conserver le dossier existant a cote avant remplacement")
    deploy.set_defaults(handler=restore)
    args = parser.parse_args()
    args.handler(args)


if __name__ == "__main__":
    main()
