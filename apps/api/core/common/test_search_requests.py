"""Checks what search asks of Elasticsearch, without connecting to it."""
from django.test import SimpleTestCase
from elasticsearch_dsl import Q, Search

from core.common.search import CustomESSearch
from core.concepts.search import ConceptFacetedSearch


class SearchRequestsTest(SimpleTestCase):
    def test_facets_ask_only_for_counts(self):
        search = Search().query('match', name='malaria').extra(rescore={'window_size': 400})

        for facets in [ConceptFacetedSearch(query='malaria', _search=search), ConceptFacetedSearch(query='malaria')]:
            request = facets.build_search().to_dict()

            self.assertEqual(request['size'], 0)
            self.assertNotIn('highlight', request)
            self.assertIn('conceptClass', request['aggs']['_filter_conceptClass']['aggs'])

    def test_each_field_is_highlighted_with_its_own_clauses(self):
        search = Search().query(
            Q('match', name={'query': 'malaria'}) | Q('wildcard', name={'value': 'malaria*'}) |
            Q('fuzzy', synonyms={'value': 'malaria'})
        ).filter('term', retired=False).filter(
            'query_string', query='bar', fields=['extras.foo']
        ).filter(~Q('wildcard', name={'value': 'falciparum*'})).query('match', **{'extras.exact': 'foo'})

        request = CustomESSearch.highlight(
            search, ['name', 'synonyms', 'extras.foo', 'extras.exact', 'description']).to_dict()

        def own(*clauses):
            return {'highlight_query': {'bool': {'should': list(clauses)}}, 'require_field_match': False}

        self.assertEqual(request['query'], search.to_dict()['query'])
        self.assertEqual(request['highlight'], {'fields': {
            'name': own({'match': {'name': {'query': 'malaria'}}}, {'wildcard': {'name': {'value': 'malaria*'}}}),
            'synonyms': own({'fuzzy': {'synonyms': {'value': 'malaria'}}}),
            'extras.foo': own({'query_string': {'query': 'bar', 'fields': ['extras.foo']}}),
            'extras.exact': own({'match': {'extras.exact': 'foo'}}),
        }})

    def test_nothing_to_highlight_without_a_query(self):
        self.assertEqual(CustomESSearch.highlight(Search(), ['name']).to_dict(), Search().to_dict())

    def test_consecutive_words_are_marked_together(self):
        marks = CustomESSearch.join_marks({
            'name': ['<em>Diabetes</em> <em>mellitus</em> tipo <em>2</em>'],
            'id': ['<em>E11</em>', '<em>E11.9</em>']
        })

        self.assertEqual(marks, {
            'name': ['<em>Diabetes mellitus</em> tipo <em>2</em>'],
            'id': ['<em>E11</em>', '<em>E11.9</em>']
        })
