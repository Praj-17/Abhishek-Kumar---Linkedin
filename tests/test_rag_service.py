"""Tests for RAG service functionality."""
import pytest
import os
import tempfile
import shutil
from app.services.rag_service import GSARulesRAG


class TestRAGService:
    """Test cases for RAG service."""
    
    def setup_method(self):
        """Set up test fixtures with temporary directory."""
        self.temp_dir = tempfile.mkdtemp()
        self.rag_service = GSARulesRAG()
        # Override the vector store path for testing
        self.rag_service.settings.vector_store_path = self.temp_dir
    
    def teardown_method(self):
        """Clean up test fixtures."""
        if os.path.exists(self.temp_dir):
            shutil.rmtree(self.temp_dir)
    
    def test_rules_loading(self):
        """Test that GSA rules are loaded correctly."""
        rules = self.rag_service.get_all_rules()
        
        assert len(rules) == 5
        
        # Check that all rule IDs are present
        rule_ids = [rule['rule_id'] for rule in rules]
        assert "R1" in rule_ids
        assert "R2" in rule_ids
        assert "R3" in rule_ids
        assert "R4" in rule_ids
        assert "R5" in rule_ids
        
        # Check specific rule content
        r1_rule = self.rag_service.get_rule_by_id("R1")
        assert r1_rule is not None
        assert "UEI" in r1_rule['content']
        assert "DUNS" in r1_rule['content']
        assert "SAM.gov" in r1_rule['content']
    
    def test_index_building(self):
        """Test vector index building."""
        # Initially index should not be built
        assert not self.rag_service.index_built
        
        # Build index
        self.rag_service.build_index()
        
        # Index should now be built
        assert self.rag_service.index_built
        assert self.rag_service.embeddings is not None
        assert len(self.rag_service.embeddings) == 5  # One embedding per rule
    
    def test_rule_retrieval(self):
        """Test rule retrieval functionality."""
        self.rag_service.build_index()
        
        # Test retrieval for identity-related query
        results = self.rag_service.retrieve_rules("UEI DUNS registration requirements", top_k=3)
        
        assert len(results) <= 3
        assert len(results) > 0
        
        # First result should be relevant (likely R1)
        top_rule, top_score = results[0]
        assert top_score > 0.0
        assert top_rule['rule_id'] in ["R1", "R2", "R3", "R4", "R5"]
        
        # R1 should be highly relevant for UEI/DUNS query
        rule_ids = [rule['rule_id'] for rule, score in results]
        assert "R1" in rule_ids
    
    def test_rule_retrieval_past_performance(self):
        """Test retrieval for past performance related queries."""
        self.rag_service.build_index()
        
        results = self.rag_service.retrieve_rules("past performance minimum value requirements", top_k=2)
        
        # Should retrieve R3 (past performance rule)
        rule_ids = [rule['rule_id'] for rule, score in results]
        assert "R3" in rule_ids
    
    def test_rule_retrieval_abstention(self):
        """Test RAG sanity - when R1 is removed, checklist should fail to cite it."""
        # Build index with all rules
        self.rag_service.build_index()
        
        # Remove R1 from rules data temporarily
        original_rules = self.rag_service.rules_data.copy()
        self.rag_service.rules_data = [rule for rule in self.rag_service.rules_data if rule['rule_id'] != "R1"]
        
        # Rebuild index without R1
        self.rag_service.index_built = False
        self.rag_service.build_index()
        
        # Try to retrieve R1-related content
        results = self.rag_service.retrieve_rules("UEI DUNS registration requirements", top_k=5)
        
        # R1 should not be in results
        rule_ids = [rule['rule_id'] for rule, score in results]
        assert "R1" not in rule_ids
        
        # Restore original rules
        self.rag_service.rules_data = original_rules
        self.rag_service.index_built = False
    
    def test_get_rule_by_id(self):
        """Test retrieval of specific rule by ID."""
        r3_rule = self.rag_service.get_rule_by_id("R3")
        assert r3_rule is not None
        assert r3_rule['rule_id'] == "R3"
        assert "25,000" in r3_rule['content']
        
        # Test non-existent rule
        non_existent = self.rag_service.get_rule_by_id("R99")
        assert non_existent is None
    
    def test_index_persistence(self):
        """Test that vector index can be saved and loaded."""
        # Build and save index
        self.rag_service.build_index()
        original_embeddings = self.rag_service.embeddings.copy()
        
        # Create new instance and load index
        new_rag_service = GSARulesRAG()
        new_rag_service.settings.vector_store_path = self.temp_dir
        
        # Should load from disk
        success = new_rag_service._load_index()
        assert success
        assert new_rag_service.index_built
        
        # Embeddings should match
        assert new_rag_service.embeddings.shape == original_embeddings.shape
    
    def test_naics_sin_mapping_r2(self):
        """Test that R2 contains proper NAICS to SIN mapping."""
        r2_rule = self.rag_service.get_rule_by_id("R2")
        assert r2_rule is not None
        
        content = r2_rule['content']
        
        # Check that mapping is present
        assert "541511" in content
        assert "54151S" in content
        assert "518210" in content
        assert "518210C" in content
    
    def test_retrieval_scoring(self):
        """Test that retrieval scoring works reasonably."""
        self.rag_service.build_index()
        
        # Test highly relevant query
        results = self.rag_service.retrieve_rules("personally identifiable information redaction", top_k=5)
        
        # Should have results
        assert len(results) > 0
        
        # Scores should be between 0 and 1
        for rule, score in results:
            assert 0.0 <= score <= 1.0
        
        # R5 should be highly relevant for PII query
        rule_ids = [rule['rule_id'] for rule, score in results]
        assert "R5" in rule_ids
