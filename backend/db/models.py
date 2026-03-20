"""SQLAlchemy ORM models for NeuroTact."""
from sqlalchemy import (
    Column, String, Integer, Float, Boolean, DateTime,
    JSON, ForeignKey, Text, Index
)
from sqlalchemy.orm import declarative_base, relationship
import datetime

Base = declarative_base()


class Player(Base):
    __tablename__ = "players"

    id            = Column(String(64), primary_key=True)      # Steam ID 64-bit
    faceit_id     = Column(String(64), nullable=True, index=True)
    display_name  = Column(String(128), nullable=False, default="Unknown")
    avatar_url    = Column(String(512), nullable=True)
    faceit_elo    = Column(Integer, default=0)
    faceit_level  = Column(Integer, default=0)
    total_matches = Column(Integer, default=0)
    created_at    = Column(DateTime, default=datetime.datetime.utcnow)
    updated_at    = Column(DateTime, default=datetime.datetime.utcnow,
                           onupdate=datetime.datetime.utcnow)

    matches       = relationship("Match", back_populates="player")
    match_stats   = relationship("PlayerMatchStats", back_populates="player")


class Match(Base):
    __tablename__ = "matches"

    id            = Column(String(128), primary_key=True)     # FACEIT ID or demo hash
    player_id     = Column(String(64), ForeignKey("players.id"), nullable=False, index=True)
    map_name      = Column(String(32), nullable=False)
    score_ct      = Column(Integer, default=0)
    score_t       = Column(Integer, default=0)
    result        = Column(String(8), nullable=True)          # win / loss / draw
    duration_secs = Column(Integer, default=0)
    total_rounds  = Column(Integer, default=0)
    played_at     = Column(DateTime, nullable=True)
    source        = Column(String(16), default="demo_upload") # faceit / valve / demo_upload
    demo_path     = Column(String(512), nullable=True)
    raw_stats     = Column(JSON, nullable=True)               # Full raw data blob
    created_at    = Column(DateTime, default=datetime.datetime.utcnow)

    player        = relationship("Player", back_populates="matches")
    events        = relationship("RoundEvent", back_populates="match",
                                 cascade="all, delete-orphan")
    stats         = relationship("PlayerMatchStats", back_populates="match",
                                 cascade="all, delete-orphan")
    coaching      = relationship("CoachingReport", back_populates="match",
                                 cascade="all, delete-orphan")


class RoundEvent(Base):
    __tablename__ = "round_events"
    __table_args__ = (
        Index("ix_round_events_match_round", "match_id", "round_num"),
        Index("ix_round_events_type", "event_type"),
    )

    id            = Column(Integer, primary_key=True, autoincrement=True)
    match_id      = Column(String(128), ForeignKey("matches.id"), nullable=False)
    round_num     = Column(Integer, nullable=False)
    tick          = Column(Integer, default=0)
    event_type    = Column(String(32), nullable=False)  # kill / death / plant / smoke / flash / he / molotov
    player_name   = Column(String(64), nullable=True)
    team          = Column(String(16), nullable=True)    # CT / TERRORIST
    victim_name   = Column(String(64), nullable=True)
    weapon        = Column(String(64), nullable=True)
    x             = Column(Float, default=0.0)
    y             = Column(Float, default=0.0)
    z             = Column(Float, default=0.0)
    px            = Column(Integer, default=0)            # Pixel X on minimap
    py            = Column(Integer, default=0)            # Pixel Y on minimap
    headshot      = Column(Boolean, default=False)
    metadata_json = Column(JSON, nullable=True)           # Extra fields (thrusmoke, noscope, etc)

    match         = relationship("Match", back_populates="events")


class PlayerMatchStats(Base):
    __tablename__ = "player_match_stats"
    __table_args__ = (
        Index("ix_pms_match_player", "match_id", "player_id"),
    )

    id                = Column(Integer, primary_key=True, autoincrement=True)
    match_id          = Column(String(128), ForeignKey("matches.id"), nullable=False)
    player_id         = Column(String(64), ForeignKey("players.id"), nullable=False)
    kills             = Column(Integer, default=0)
    deaths            = Column(Integer, default=0)
    assists           = Column(Integer, default=0)
    headshot_pct      = Column(Float, default=0.0)
    adr               = Column(Float, default=0.0)       # Average damage per round
    kast              = Column(Float, default=0.0)       # % rounds with K/A/S/T
    utility_damage    = Column(Float, default=0.0)
    flash_assists     = Column(Integer, default=0)
    enemies_flashed   = Column(Integer, default=0)
    first_kills       = Column(Integer, default=0)
    first_deaths      = Column(Integer, default=0)
    clutch_kills      = Column(Integer, default=0)
    economy_rating    = Column(Float, default=0.0)
    rating_2          = Column(Float, default=0.0)       # HLTV 2.0-style rating
    smokes_thrown     = Column(Integer, default=0)
    flashes_thrown    = Column(Integer, default=0)
    he_thrown         = Column(Integer, default=0)
    molotovs_thrown   = Column(Integer, default=0)

    match             = relationship("Match", back_populates="stats")
    player            = relationship("Player", back_populates="match_stats")


class CoachingReport(Base):
    __tablename__ = "coaching_reports"

    id            = Column(Integer, primary_key=True, autoincrement=True)
    match_id      = Column(String(128), ForeignKey("matches.id"), nullable=False)
    llm_provider  = Column(String(16), default="ollama")  # ollama / anthropic
    model_name    = Column(String(64), default="mistral")
    prompt_tokens = Column(Integer, default=0)
    report_text   = Column(Text, nullable=False)
    top_mistakes  = Column(JSON, nullable=True)           # [{round, description}, ...]
    improvements  = Column(JSON, nullable=True)           # [str, ...]
    created_at    = Column(DateTime, default=datetime.datetime.utcnow)

    match         = relationship("Match", back_populates="coaching")


class MatchAnalysis(Base):
    """Cached deep-analysis results (blame, peek-IQ, tilt, etc.)."""
    __tablename__ = "match_analyses"

    id            = Column(Integer, primary_key=True, autoincrement=True)
    match_id      = Column(String(128), ForeignKey("matches.id"), nullable=False, unique=True, index=True)
    analysis_json = Column(JSON, nullable=False)
    created_at    = Column(DateTime, default=datetime.datetime.utcnow)


class GSISession(Base):
    """Tracks active GSI sessions for live coaching."""
    __tablename__ = "gsi_sessions"

    id            = Column(Integer, primary_key=True, autoincrement=True)
    steam_id      = Column(String(64), nullable=False, index=True)
    map_name      = Column(String(32), nullable=True)
    started_at    = Column(DateTime, default=datetime.datetime.utcnow)
    ended_at      = Column(DateTime, nullable=True)
    total_rounds  = Column(Integer, default=0)
    alerts_fired  = Column(Integer, default=0)
    is_active     = Column(Boolean, default=True)
