from abc import ABC, abstractmethod
import re


def parse_skills(value):
    """Return unique, display-ready skills from comma, semicolon, or line-separated text."""
    skills = []
    seen = set()
    for raw_skill in re.split(r'[,;\n]+', value or ''):
        skill = raw_skill.strip()
        key = skill.casefold()
        if skill and key not in seen:
            skills.append(skill)
            seen.add(key)
    return skills


class CandidateMatchingStrategy(ABC):
    """Interface for interchangeable candidate-matching algorithms."""

    @abstractmethod
    def match(self, job, profile):
        """Return the matched required skills and percentage score."""


def _visible_skills(profile):
    return {
        skill.casefold()
        for skill in parse_skills(profile.skills if profile.show_skills else '')
    }


def _score_matches(required_skills, candidate_skills, project_text=''):
    if not required_skills:
        return [], 0

    matched_skills = []
    for required_skill in required_skills:
        key = required_skill.casefold()
        visible_in_projects = bool(re.search(
            rf'(?<!\w){re.escape(required_skill)}(?!\w)',
            project_text,
            flags=re.IGNORECASE,
        ))
        if key in candidate_skills or visible_in_projects:
            matched_skills.append(required_skill)

    score = round((len(matched_skills) / len(required_skills)) * 100)
    return matched_skills, score


class SkillsOnlyStrategy(CandidateMatchingStrategy):
    """Match job requirements only against skills the candidate shares."""

    def match(self, job, profile):
        return _score_matches(parse_skills(job.skills), _visible_skills(profile))


class SkillsAndProjectsStrategy(CandidateMatchingStrategy):
    """Match requirements against shared skills and visible project details."""

    def match(self, job, profile):
        project_text = ''
        if profile.show_projects:
            project_text = ' '.join(
                f'{project.name} {project.description}'
                for project in profile.projects.all()
            )
        return _score_matches(
            parse_skills(job.skills),
            _visible_skills(profile),
            project_text,
        )


class CandidateMatcher:
    """Context that delegates scoring to the selected strategy."""

    def __init__(self, strategy):
        self.set_strategy(strategy)

    def set_strategy(self, strategy):
        if not isinstance(strategy, CandidateMatchingStrategy):
            raise TypeError('strategy must implement CandidateMatchingStrategy')
        self.strategy = strategy

    def match(self, job, profile):
        return self.strategy.match(job, profile)


def candidate_match(job, profile):
    """Preserve the original default matching behavior for existing callers."""
    matcher = CandidateMatcher(SkillsAndProjectsStrategy())
    return matcher.match(job, profile)
