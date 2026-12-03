"""Create the Azure AI Search index: keyword fields + 1536-dim vector (HNSW)
+ semantic config + allowed_roles for security trimming."""
import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from azure.core.credentials import AzureKeyCredential
from azure.search.documents.indexes import SearchIndexClient
from azure.search.documents.indexes.models import (
    SearchIndex, SimpleField, SearchableField, SearchField, SearchFieldDataType,
    VectorSearch, HnswAlgorithmConfiguration, VectorSearchProfile,
    SemanticConfiguration, SemanticPrioritizedFields, SemanticField, SemanticSearch)
from app.config import env

fields = [
    SimpleField(name="id", type=SearchFieldDataType.String, key=True),
    SimpleField(name="cid", type=SearchFieldDataType.String),
    SearchableField(name="content", type=SearchFieldDataType.String),
    SearchableField(name="section", type=SearchFieldDataType.String, filterable=True),
    SimpleField(name="source", type=SearchFieldDataType.String, filterable=True),
    SimpleField(name="owner_team", type=SearchFieldDataType.String, filterable=True),
    SearchField(name="allowed_roles", type=SearchFieldDataType.Collection(SearchFieldDataType.String), filterable=True),
    SearchField(name="content_vector", type=SearchFieldDataType.Collection(SearchFieldDataType.Single),
                searchable=True, vector_search_dimensions=1536, vector_search_profile_name="vp"),
]
index = SearchIndex(
    name=env("SEARCH_INDEX", "policies"), fields=fields,
    vector_search=VectorSearch(algorithms=[HnswAlgorithmConfiguration(name="hnsw")],
                               profiles=[VectorSearchProfile(name="vp", algorithm_configuration_name="hnsw")]),
    semantic_search=SemanticSearch(configurations=[SemanticConfiguration(
        name="sem", prioritized_fields=SemanticPrioritizedFields(
            content_fields=[SemanticField(field_name="content")],
            title_fields=[SemanticField(field_name="section")]))]))
SearchIndexClient(env("SEARCH_ENDPOINT"), AzureKeyCredential(env("SEARCH_API_KEY"))).create_or_update_index(index)
print("index ready")
